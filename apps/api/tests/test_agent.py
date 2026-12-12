"""Agent loop with a fake Gemini: tools run in code, the trace is recorded, busy model → backup."""

from types import SimpleNamespace

from google.genai import errors as genai_errors
from sqlalchemy import select

from app.core.config import get_settings
from app.models import AgentAction, AgentRun, Item, PurchaseOrder, Restaurant, StockCount
from app.services import agent, gemini, runs
from app.services.external import Signals
from tests.conftest import login


def _resp(calls=None, text=None):
    content = SimpleNamespace(role="model", parts=[])
    return SimpleNamespace(
        function_calls=calls,
        text=text,
        candidates=[SimpleNamespace(content=content)],
        usage_metadata=SimpleNamespace(prompt_token_count=100, candidates_token_count=20),
    )


def test_chat_note_records_waste_through_a_tool(db, monkeypatch):
    replies = iter(
        [
            _resp(
                calls=[
                    SimpleNamespace(
                        name="record_waste",
                        args={
                            "item_name": "tomatoes",
                            "quantity": 2,
                            "reason": "waste",
                            "note": "spoiled",
                        },
                    )
                ]
            ),
            _resp(text="Recorded 2 kg of tomatoes as waste."),
        ]
    )
    monkeypatch.setattr(
        gemini,
        "generate",
        lambda contents, config, reasoning=False: gemini.AIResult(
            next(replies), "fake-model", 100, 20, 5
        ),
    )
    monkeypatch.setattr(agent.types, "Content", lambda **kw: SimpleNamespace(**kw))
    monkeypatch.setattr(agent.types.Part, "from_function_response", staticmethod(lambda **kw: kw))
    r = db.scalar(select(Restaurant))
    before = db.scalar(select(Item).where(Item.name == "Tomatoes")).on_hand
    run, _ = agent.chat(db, r, "owner", "2 kg tomatoes spoiled")
    after = db.scalar(select(Item).where(Item.name == "Tomatoes")).on_hand
    assert after == before - 2
    assert run.status == "ok" and run.input_tokens == 200
    assert [s["name"] for s in run.steps] == ["record_waste", "reply"]


def test_busy_model_switches_to_backup(monkeypatch):
    calls = []

    class Models:
        def generate_content(self, model, contents, config):
            calls.append(model)
            if model == "gemini-3.5-flash-lite":
                raise genai_errors.ServerError(503, {"error": {"message": "high demand"}})
            return _resp(text="ok")

    monkeypatch.setattr(gemini, "client", lambda: SimpleNamespace(models=Models()))
    monkeypatch.setattr(gemini.time, "sleep", lambda s: None)
    result = gemini.generate(["hi"], None)
    assert result.model == "gemini-3.1-flash-lite"
    assert calls == ["gemini-3.5-flash-lite", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]


def test_no_api_key_fails_safely(db):
    r = db.scalar(select(Restaurant))
    run, _ = agent.chat(db, r, "owner", "how much chicken do we have?")
    assert run.status == "failed" and "busy" in run.reply_text
    assert db.query(AgentRun).count() == 1


def _script(monkeypatch, *turns):
    """Fake Gemini: each turn is a list of (tool, args) calls, or a final text reply."""
    replies = iter(
        [
            _resp(text=t)
            if isinstance(t, str)
            else _resp(calls=[SimpleNamespace(name=n, args=a) for n, a in t])
            for t in turns
        ]
    )
    monkeypatch.setattr(
        gemini,
        "generate",
        lambda contents, config, reasoning=False: gemini.AIResult(
            next(replies), "fake-model", 100, 20, 5
        ),
    )
    monkeypatch.setattr(agent.types, "Content", lambda **kw: SimpleNamespace(**kw))
    monkeypatch.setattr(agent.types.Part, "from_function_response", staticmethod(lambda **kw: kw))

    def stream(contents, config, on_text):
        result = gemini.generate(contents, config)
        if result.response.text:
            for word in result.response.text.split(" "):
                on_text(word + " ")
        return result

    monkeypatch.setattr(gemini, "generate_stream", stream)


def test_count_in_chat_is_a_real_count_with_a_gap(db, monkeypatch):
    _script(
        monkeypatch,
        [("record_stock_count", {"item_name": "chicken", "counted_quantity": 1})],
        "Recorded.",
    )
    r = db.scalar(select(Restaurant))
    run, actions = agent.chat(db, r, "kitchen@demo-bistro.test", "chicken is 1 kg", role="staff")
    c = db.scalar(select(StockCount))
    assert c is not None and c.status == "open" and c.gap_quantity < 0
    assert actions == [] and run.status == "ok"


def test_proposal_changes_nothing_until_confirmed_then_runs_once(
    db, client, monkeypatch, fake_mail
):
    r = db.scalar(select(Restaurant))
    runs.morning_run(db, r, signals=Signals())
    held = db.scalar(select(PurchaseOrder).where(PurchaseOrder.status == "awaiting_approval"))
    _script(
        monkeypatch,
        [("propose_order_decision", {"order_number": held.number, "mode": "once"})],
        "Please confirm below.",
    )
    h = login(client)
    res = client.post(
        "/v1/agent/chat",
        json={
            "message": f"approve order {held.number}",
            "history": [{"role": "user", "text": "hi"}],
        },
        headers=h,
    ).json()
    assert len(res["actions"]) == 1 and "Approve order" in res["actions"][0]["title"]
    db.refresh(held)
    assert held.status == "awaiting_approval"  # nothing happened yet
    staff = login(client, "kitchen@demo-bistro.test")
    aid = res["actions"][0]["id"]
    assert client.post(f"/v1/agent/actions/{aid}/confirm", headers=staff).status_code == 403
    done = client.post(f"/v1/agent/actions/{aid}/confirm", headers=h).json()
    assert done["status"] == "done"
    db.refresh(held)
    assert held.status in ("sent", "approved")
    assert client.post(f"/v1/agent/actions/{aid}/confirm", headers=h).status_code == 409


def test_rule_change_and_extra_order_through_confirm(db, client, monkeypatch, fake_mail):
    _script(
        monkeypatch,
        [
            ("propose_rule_change", {"rule": "max_price_rise_pct", "value": "15"}),
            ("propose_extra_order", {"item_name": "tomatoes", "quantity": 10}),
        ],
        "Please confirm both below.",
    )
    h = login(client)
    res = client.post("/v1/agent/chat", json={"message": "x"}, headers=h).json()
    assert [a["status"] for a in res["actions"]] == ["pending", "pending"], res["steps"]
    for a in res["actions"]:
        out = client.post(f"/v1/agent/actions/{a['id']}/confirm", headers=h).json()
        assert out["status"] == "done", out
    r = db.scalar(select(Restaurant))
    db.refresh(r)
    assert float(r.max_price_rise_pct) == 15
    assert db.scalar(select(PurchaseOrder).where(PurchaseOrder.reason.like("%chat%"))) is not None


def test_add_supplier_through_chat(db, client, monkeypatch):
    _script(
        monkeypatch,
        [
            (
                "propose_supplier_add",
                {
                    "name": "Ayele Abebe Vegetable Store",
                    "email": "ayele@example.com",
                    "delivery_days": 1,
                    "items": [{"item_name": "tomatoes", "price": 85}],
                },
            )
        ],
        "Please confirm below.",
    )
    h = login(client)
    res = client.post("/v1/agent/chat", json={"message": "x"}, headers=h).json()
    [a] = res["actions"]
    assert "Tomatoes: ETB 85.00" in " ".join(a["details"])
    out = client.post(f"/v1/agent/actions/{a['id']}/confirm", headers=h).json()
    assert out["status"] == "done", out
    sups = client.get("/v1/suppliers", headers=h).json()["suppliers"]
    new = next(x for x in sups if x["name"] == "Ayele Abebe Vegetable Store")
    assert new["prices"][0]["agreed"] == 85 and new["approved"]
    # the same name twice is refused, on the screen too
    again = client.post(
        "/v1/suppliers", json={"name": "ayele abebe vegetable store", "email": "a@b.co"}, headers=h
    )
    assert again.status_code == 409


def test_short_delivery_note_not_a_credit(db, client, monkeypatch, fake_mail):
    """Order #1 arrived 3 kg short. That's a note to the supplier, drafted from the receipt,
    sent only after Confirm; no credit request exists until an invoice is checked."""
    h = login(client)
    decisions = client.get("/v1/dashboard", headers=h).json()["decisions"]
    assert any(d["title"] == "Short delivery: order #1" for d in decisions)
    _script(monkeypatch, [("propose_send_credit_request", {"invoice_number": "INV-2041"})], "x")
    res = client.post("/v1/agent/chat", json={"message": "x"}, headers=h).json()
    assert res["actions"] == [] and res["steps"][0]["ok"] is False  # no invoice, no credit
    _script(monkeypatch, [("propose_shortage_notice", {"order_number": 1})], "Please confirm.")
    res = client.post("/v1/agent/chat", json={"message": "x"}, headers=h).json()
    [a] = res["actions"]
    assert "Chicken: 17 of 20 kg received, 3 missing (ETB 1,950.00)" in a["details"][0]
    out = client.post(f"/v1/agent/actions/{a['id']}/confirm", headers=h).json()
    assert out["status"] == "done", out
    assert fake_mail[-1].subject == "Short delivery: order #1"
    assert "17 of 20 kg received (3 kg missing)" in fake_mail[-1].body
    order = client.get("/v1/orders", headers=h).json()["orders"][-1]
    full = client.get(f"/v1/orders/{order['id']}", headers=h).json()
    assert full["shortage_notice"]["status"] == "sent" and full["shortage"][0]["missing"] == 3


def test_last_step_answers_instead_of_giving_up(db, monkeypatch):
    """On its last step the model gets no tools, so it must answer with what it found."""
    steps = get_settings().agent_max_steps
    _script(
        monkeypatch,
        *[[("list_orders", {"limit": i})] for i in range(1, steps)],
        "Here is what I found.",
    )
    configs = []
    fake = gemini.generate
    monkeypatch.setattr(
        gemini,
        "generate",
        lambda c, config, reasoning=False: configs.append(config) or fake(c, config),
    )
    r = db.scalar(select(Restaurant))
    run, _ = agent.chat(db, r, "owner", "x")
    assert run.reply_text == "Here is what I found."
    assert configs[-1].tool_config.function_calling_config.mode == "NONE"
    assert configs[0].tool_config is None


def test_invalid_proposal_is_refused_with_a_reason(db, monkeypatch):
    _script(
        monkeypatch,
        [("propose_rule_change", {"rule": "delete_everything", "value": "1"})],
        "That rule doesn't exist.",
    )
    r = db.scalar(select(Restaurant))
    run, actions = agent.chat(db, r, "owner", "x")
    assert actions == [] and run.steps[0]["ok"] is False
    assert db.scalar(select(AgentAction)) is None


def test_staff_cannot_get_manager_proposals(db, monkeypatch):
    _script(monkeypatch, [("propose_run_planning", {})], "Only a manager can.")
    r = db.scalar(select(Restaurant))
    _, actions = agent.chat(db, r, "kitchen@demo-bistro.test", "run the plan", role="staff")
    assert actions == []


def test_conversation_is_saved_remembered_and_private(db, client, monkeypatch):
    seen = []
    real = gemini.generate

    def fake(contents, config, reasoning=False):
        seen.append(len(contents))
        return gemini.AIResult(_resp(text="ok"), "fake-model", 10, 5, 1)

    monkeypatch.setattr(gemini, "generate", fake)
    monkeypatch.setattr(agent.types, "Content", lambda **kw: SimpleNamespace(**kw))
    monkeypatch.setattr(agent, "title_for", lambda message, reply: "Chicken stock")
    h = login(client)
    first = client.post("/v1/agent/chat", json={"message": "How much chicken?"}, headers=h).json()
    cid = first["conversation_id"]
    client.post("/v1/agent/chat", json={"message": "and beef?", "conversation_id": cid}, headers=h)
    assert seen == [1, 3]  # the second turn sees the first question and answer
    listed = client.get("/v1/agent/conversations", headers=h).json()["conversations"]
    assert [c["title"] for c in listed] == ["Chicken stock"]  # a short title, not the question
    msgs = client.get(f"/v1/agent/conversations/{cid}", headers=h).json()["messages"]
    assert [m["role"] for m in msgs] == ["user", "agent", "user", "agent"]
    staff = login(client, "kitchen@demo-bistro.test")
    assert client.get(f"/v1/agent/conversations/{cid}", headers=staff).status_code == 404
    assert client.delete(f"/v1/agent/conversations/{cid}", headers=h).status_code == 200
    assert client.get("/v1/agent/conversations", headers=h).json()["conversations"] == []
    assert db.query(AgentRun).count() == 2  # runs stay in the audit trail
    del real


def test_stream_sends_live_steps_then_the_result(db, client, monkeypatch):
    import json

    _script(monkeypatch, [("get_stock", {"item_name": "beef"})], "We have 30 kg.")
    h = login(client)
    with client.stream("POST", "/v1/agent/chat/stream", json={"message": "beef?"}, headers=h) as r:
        events = [json.loads(line) for line in r.iter_lines() if line]
    kinds = [e["type"] for e in events]
    assert kinds[0] == "thinking" and "step" in kinds and "step_done" in kinds
    assert kinds[-1] == "done" and events[-1]["result"]["reply"] == "We have 30 kg."
    assert "".join(e["text"] for e in events if e["type"] == "delta").strip() == "We have 30 kg."
