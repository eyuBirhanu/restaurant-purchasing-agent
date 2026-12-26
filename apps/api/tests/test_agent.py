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


def test_chat_waste_is_a_card_and_changes_stock_only_when_confirmed(db, client, monkeypatch):
    _script(
        monkeypatch,
        [("propose_waste", {"item_name": "tomatoes", "quantity": 2, "reason": "waste"})],
        "Please confirm below.",
    )
    tomatoes = db.scalar(select(Item).where(Item.name == "Tomatoes"))
    before = tomatoes.on_hand
    staff = login(client, "kitchen@demo-bistro.test")
    res = client.post("/v1/agent/chat", json={"message": "2 kg tomatoes spoiled"}, headers=staff)
    card = res.json()["actions"][0]
    db.refresh(tomatoes)
    assert tomatoes.on_hand == before and "Record 2 kg Tomatoes as waste" in card["title"]
    done = client.post(f"/v1/agent/actions/{card['id']}/confirm", headers=staff).json()
    assert done["status"] == "done"  # staff confirm their own waste note
    db.refresh(tomatoes)
    assert tomatoes.on_hand == before - 2


def test_chat_waste_more_than_stock_is_refused(db, monkeypatch):
    _script(
        monkeypatch,
        [("propose_waste", {"item_name": "tomatoes", "quantity": 9999})],
        "Sorry.",
    )
    run, actions = agent.chat(db, db.scalar(select(Restaurant)), "owner", "9999 kg tomatoes off")
    assert actions == [] and "more than" in str(run.steps[0]["result"])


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


def test_count_correction_replaces_the_first_count(db, client, monkeypatch):
    """'chicken is 1 kg' then 'sorry, I meant 14': one count of 14 against the same
    expected amount, and no leftover gap from the wrong number."""
    chicken = db.scalar(select(Item).where(Item.name == "Chicken"))
    expected = chicken.on_hand
    staff = login(client, "kitchen@demo-bistro.test")
    for text, args in (
        ("chicken is 1 kg", {"item_name": "chicken", "counted_quantity": 1}),
        ("sorry, I meant 14", {"item_name": "chicken", "counted_quantity": 14}),
    ):
        _script(monkeypatch, [("propose_stock_count", args)], "Please confirm.")
        res = client.post("/v1/agent/chat", json={"message": text}, headers=staff).json()
        card = res["actions"][0]
        ok = client.post(f"/v1/agent/actions/{card['id']}/confirm", headers=staff)
        assert ok.status_code == 200, ok.text
    live = db.scalars(select(StockCount).where(StockCount.status != "replaced")).all()
    assert len(live) == 1 and live[0].counted_quantity == 14
    assert live[0].expected_quantity == expected
    db.refresh(chicken)
    assert chicken.on_hand == 14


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
    run, actions = agent.chat(db, r, "kitchen@demo-bistro.test", "run the plan", role="staff")
    assert actions == [] and "Only the manager" in str(run.steps[0]["result"])


def test_a_made_up_approval_tool_tells_staff_only_the_manager_can(db, monkeypatch):
    """The AI once invented a tool name for staff, got "Unknown tool" and kept trying."""
    _script(monkeypatch, [("propose_approve_order", {"order_number": 1})], "Only a manager can.")
    r = db.scalar(select(Restaurant))
    run, actions = agent.chat(db, r, "kitchen@demo-bistro.test", "Approve order 1", role="staff")
    assert actions == [] and "Only the manager" in str(run.steps[0]["result"])
    assert db.scalar(select(AgentAction)) is None


def test_staff_and_managers_get_their_own_instructions(db, monkeypatch):
    prompts = []

    def fake(contents, config, reasoning=False):
        prompts.append(config.system_instruction)
        return gemini.AIResult(_resp(text="ok"), "fake-model", 10, 5, 1)

    monkeypatch.setattr(gemini, "generate", fake)
    r = db.scalar(select(Restaurant))
    agent.chat(db, r, "kitchen@demo-bistro.test", "Approve order 1", role="staff")
    agent.chat(db, r, "manager@demo-bistro.test", "Approve order 1", role="manager")
    assert agent.STAFF_CAN in prompts[0] and agent.MANAGER_CAN not in prompts[0]
    assert agent.MANAGER_CAN in prompts[1] and agent.STAFF_CAN not in prompts[1]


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


# ----- Phase 6: agent quality -----


def test_yes_twice_points_to_the_waiting_card(db, client, monkeypatch):
    h = login(client)
    _script(
        monkeypatch, [("propose_rule_change", {"rule": "max_price_rise_pct", "value": 8})], "Ok."
    )
    first = client.post(
        "/v1/agent/chat", json={"message": "set price rise to 8%"}, headers=h
    ).json()
    _script(
        monkeypatch, [("propose_rule_change", {"rule": "max_price_rise_pct", "value": 8})], "Ok."
    )
    again = client.post(
        "/v1/agent/chat",
        json={"message": "yes do it", "conversation_id": first["conversation_id"]},
        headers=h,
    ).json()
    assert again["actions"] == [] and "already waiting" in str(again["steps"][0]["result"])


def test_no_op_change_is_refused(db, monkeypatch):
    r = db.scalar(select(Restaurant))
    current = float(r.max_price_rise_pct)
    _script(
        monkeypatch,
        [("propose_rule_change", {"rule": "max_price_rise_pct", "value": current})],
        ".",
    )
    run, actions = agent.chat(db, r, "owner", "set it")
    assert actions == [] and "already" in str(run.steps[0]["result"])


def test_menu_price_card(db, client, monkeypatch):
    from app.models import MenuItem

    dish = db.scalar(select(MenuItem))
    _script(monkeypatch, [("propose_menu_price", {"dish_name": dish.name, "price": 999})], ".")
    h = login(client)
    res = client.post("/v1/agent/chat", json={"message": "price it"}, headers=h).json()
    assert res["actions"], res["steps"][0].get("result")
    card = res["actions"][0]
    assert "999" in card["title"]
    assert client.post(f"/v1/agent/actions/{card['id']}/confirm", headers=h).json()["status"] == (
        "done"
    )
    db.refresh(dish)
    assert dish.price == 999


def test_staff_get_only_staff_tools():
    names = {f.name for f in agent.STAFF_TOOLS[0].function_declarations}
    assert "propose_waste" in names and "propose_stock_count" in names
    assert not {"propose_order_decision", "propose_rule_change"} & names


def test_spend_question_uses_the_report_numbers(db):
    from app.services import report

    r = db.scalar(select(Restaurant))
    tools = agent.Tools(db, r, "owner", "manager", None)
    assert tools.get_weekly_report()["money"] == report.build(db, r)["money"]


def test_staff_record_a_short_delivery_through_the_chat(db, client, monkeypatch, fake_mail):
    r = db.scalar(select(Restaurant))
    runs.morning_run(db, r, signals=Signals())
    db.commit()
    sent = db.scalar(select(PurchaseOrder).where(PurchaseOrder.status == "sent"))
    first = sent.lines[0]
    name = db.get(Item, first.item_id).name
    args = {"order_number": sent.number, "items": [{"item_name": name, "quantity": 1}]}
    _script(monkeypatch, [("propose_record_delivery", args)], "Please confirm.")
    staff = login(client, "kitchen@demo-bistro.test")
    res = client.post("/v1/agent/chat", json={"message": "delivery came"}, headers=staff).json()
    assert res["actions"], res["steps"][0].get("result")
    card = res["actions"][0]
    assert any(f"{name}: 1 of" in d for d in card["details"])
    db.refresh(sent)
    assert sent.status == "sent"  # nothing changes before Confirm
    done = client.post(f"/v1/agent/actions/{card['id']}/confirm", headers=staff).json()
    assert done["status"] == "done", done
    db.refresh(sent)
    assert sent.status == "partly_received"


def test_first_requests_at_the_same_time_share_one_gemini_client(monkeypatch):
    import time
    from concurrent.futures import ThreadPoolExecutor

    made = []

    def slow_client(**kwargs):
        time.sleep(0.05)
        made.append(object())
        return made[-1]

    monkeypatch.setattr(gemini, "_client", None)
    monkeypatch.setattr(gemini.genai, "Client", slow_client)
    monkeypatch.setattr(gemini, "get_settings", lambda: SimpleNamespace(gemini_api_key="test"))
    with ThreadPoolExecutor(4) as pool:
        clients = list(pool.map(lambda _: gemini.client(), range(4)))
    assert len(made) == 1 and all(c is made[0] for c in clients)
