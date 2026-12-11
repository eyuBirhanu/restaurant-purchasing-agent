"""Agent loop with a fake Gemini: tools run in code, the trace is recorded, busy model → backup."""

from types import SimpleNamespace

from google.genai import errors as genai_errors
from sqlalchemy import select

from app.models import AgentRun, Item, Restaurant
from app.services import agent, gemini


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
                        name="record_stock_change",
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
    run = agent.chat(db, r, "owner", "2 kg tomatoes spoiled")
    after = db.scalar(select(Item).where(Item.name == "Tomatoes")).on_hand
    assert after == before - 2
    assert run.status == "ok" and run.input_tokens == 200
    assert [s["name"] for s in run.steps] == ["record_stock_change", "reply"]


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
    run = agent.chat(db, r, "owner", "how much chicken do we have?")
    assert run.status == "failed" and "busy" in run.reply_text
    assert db.query(AgentRun).count() == 1
