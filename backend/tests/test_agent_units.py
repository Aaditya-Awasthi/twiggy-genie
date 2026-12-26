import time

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from app.agent import llm
from app.agent.affirm import is_affirmative, wants_cancel
from app.agent.gate import OrderGate
from app.agent.mcp_tools import ToolOutcome, clean_schema, trim_for_model
from app.agent.sessions import trim_history

# ---------- the yes-detector ----------


@pytest.mark.parametrize(
    "text",
    ["yes", "Yes!", "y", "yep", "ok", "okay", "sure", "yes please", "go ahead", "place it",
     "yes, place the order", "confirm", "haan", "haan kar do", "kar do", "bilkul", "👍",
     "ok go ahead please", "Yes, confirm it."],
)  # fmt: skip
def test_plain_agreement_is_a_yes(text):
    assert is_affirmative(text)


@pytest.mark.parametrize(
    "text",
    ["", "no", "yes but add a coke", "ok no wait", "yes?", "not yet", "cancel", "maybe",
     "what is the total", "make it 3 biryanis", "the order", "nahi", "haan par paneer hata do",
     "yes " * 9, "ok change the address", "don't order", "wait", "ruko"],
)  # fmt: skip
def test_anything_else_is_not_a_yes(text):
    assert not is_affirmative(text)


def test_cancel_requests():
    assert wants_cancel("please cancel my order")
    assert wants_cancel("order radd kar do")
    assert not wants_cancel("where is my order")


# ---------- the order gate ----------


def preview(total=300, reconfirm=False, cid="conf_1"):
    return ToolOutcome(
        "preview_order",
        True,
        data={"confirmation_id": cid, "total": total, "needs_total_reconfirmation": reconfirm},
    )


def ok(name):
    return ToolOutcome(name, True, data={})


def place(cid="conf_1"):
    return {"confirmation_id": cid}


def test_cannot_place_without_a_preview():
    g = OrderGate()
    g.start_turn("yes")
    d = g.authorize("place_order", place())
    assert not d.allowed and d.refusal.error["code"] == "gate_no_preview"


def test_cannot_place_in_the_turn_the_preview_was_made():
    g = OrderGate()
    g.start_turn("order a biryani, yes place it")
    g.record("preview_order", preview())
    d = g.authorize("place_order", place())
    assert d.refusal.error["code"] == "gate_preview_not_shown_yet"


def test_a_yes_in_the_next_turn_places_the_order():
    g = OrderGate()
    g.start_turn("order a biryani")
    g.record("preview_order", preview())
    g.start_turn("yes")
    d = g.authorize("place_order", place())
    assert d.allowed and d.args == {"confirmation_id": "conf_1"}


def test_something_other_than_yes_does_not_place():
    g = OrderGate()
    g.start_turn("order")
    g.record("preview_order", preview())
    g.start_turn("hmm what about the ETA?")
    assert g.authorize("place_order", place()).refusal.error["code"] == "gate_needs_user_yes"


def test_wrong_confirmation_id_is_refused():
    g = OrderGate()
    g.start_turn("order")
    g.record("preview_order", preview())
    g.start_turn("yes")
    d = g.authorize("place_order", place("conf_other"))
    assert d.refusal.error["code"] == "gate_wrong_confirmation"


def test_a_cart_change_voids_the_preview():
    g = OrderGate()
    g.start_turn("order")
    g.record("preview_order", preview())
    g.start_turn("add a coke")
    g.record("add_to_cart", ok("add_to_cart"))
    g.start_turn("yes")
    assert g.authorize("place_order", place()).refusal.error["code"] == "gate_no_preview"


def test_failed_tool_calls_do_not_change_the_gate():
    g = OrderGate()
    g.start_turn("order")
    g.record("preview_order", preview())
    g.record("add_to_cart", ToolOutcome("add_to_cart", False, error={"code": "x"}))
    assert g.pending is not None


def test_above_2000_needs_a_second_yes_and_the_code_supplies_the_total():
    g = OrderGate()
    g.start_turn("order 50 biryanis")
    g.record("preview_order", preview(total=2500, reconfirm=True))
    g.start_turn("yes")
    first = g.authorize("place_order", place())
    assert first.refusal.error["code"] == "gate_reconfirm_required"
    again = g.authorize("place_order", place())  # same turn: still not allowed
    assert again.refusal.error["code"] == "gate_reconfirm_required"
    g.start_turn("hmm")
    assert g.authorize("place_order", place()).refusal.error["code"] == "gate_needs_user_yes"
    g.start_turn("yes, confirm")
    final = g.authorize("place_order", place())
    assert final.allowed
    assert final.args == {"confirmation_id": "conf_1", "confirmed_total": 2500}


def test_the_model_cannot_pass_its_own_confirmed_total():
    g = OrderGate()
    g.start_turn("order")
    g.record("preview_order", preview(total=500))
    g.start_turn("yes")
    d = g.authorize("place_order", {"confirmation_id": "conf_1", "confirmed_total": 1})
    assert d.allowed and d.args == {"confirmation_id": "conf_1"}


def test_cancel_only_when_the_user_asked():
    g = OrderGate()
    g.start_turn("where is my food?")
    assert g.authorize("cancel_order", {"order_id": "TW-1"}).refusal.error["code"] == (
        "gate_cancel_not_requested"
    )
    g.start_turn("cancel it please")
    assert g.authorize("cancel_order", {"order_id": "TW-1"}).allowed


def test_read_only_and_cart_tools_always_pass():
    g = OrderGate()
    g.start_turn("hi")
    for name in ("search_restaurants", "get_menu", "add_to_cart", "view_cart", "preview_order"):
        assert g.authorize(name, {}).allowed


# ---------- schema cleaning and history ----------


def test_clean_schema_removes_what_gemini_rejects():
    schema = {
        "type": "object",
        "title": "x",
        "additionalProperties": False,
        "properties": {
            "a": {"anyOf": [{"type": "integer", "minimum": 1}, {"type": "null"}], "default": None},
            "b": {"type": "string", "title": "B", "default": "x"},
            "c": {"type": "array", "items": {"type": "string"}, "default": []},
        },
        "required": ["b"],
    }
    clean = clean_schema(schema)
    assert clean["properties"]["a"] == {"type": "integer", "minimum": 1}
    assert clean["properties"]["b"] == {"type": "string"}
    assert clean["properties"]["c"] == {"type": "array", "items": {"type": "string"}}
    assert clean["required"] == ["b"]
    flat = str(clean)
    for banned in ("anyOf", "title", "default", "additionalProperties"):
        assert banned not in flat


def test_trim_history_cuts_at_a_user_message_and_keeps_tool_pairs():
    history = []
    for i in range(10):
        history += [
            HumanMessage(f"q{i}"),
            AIMessage("", tool_calls=[{"name": "t", "args": {}, "id": f"c{i}"}]),
            ToolMessage("{}", tool_call_id=f"c{i}", name="t"),
            AIMessage(f"a{i}"),
        ]
    out = trim_history(history, limit=14)
    assert isinstance(out[0], HumanMessage)
    assert len(out) <= 14
    assert out[-1] is history[-1]
    assert trim_history(history[:6], limit=14) == history[:6]


def test_trimming_keeps_what_the_model_needs_and_drops_the_rest():
    data = {
        "count": 1,
        "results": [
            {
                "restaurant": {
                    "id": "R001", "name": "Spice", "description": "long text", "open_hours": "1-2",
                    "description_flagged": False, "rating": 4.5, "is_open": True,
                },
                "eta_minutes": 30,
                "dishes": [
                    {
                        "id": "D1", "restaurant_id": "R001", "name": "Biryani", "price": 200,
                        "allergens": ["dairy"], "veg_type": "veg", "prep_minutes": 20,
                        "conflicts": [],
                    }
                ],
            }
        ],
    }  # fmt: skip
    out = trim_for_model(data)
    dish = out["results"][0]["dishes"][0]
    assert dish == {"id": "D1", "name": "Biryani", "price": 200, "allergens": ["dairy"],
                    "veg_type": "veg"}  # fmt: skip
    restaurant = out["results"][0]["restaurant"]
    assert "description" not in restaurant and "open_hours" not in restaurant
    assert restaurant["id"] == "R001" and restaurant["is_open"] is True
    assert "description_flagged" not in restaurant
    flagged = trim_for_model({"description_flagged": True, "conflicts": ["x"]})
    assert flagged == {"description_flagged": True, "conflicts": ["x"]}
    assert len(str(out)) < len(str(data))


def test_llm_primary_setting_decides_the_order(monkeypatch):
    from app.agent import llm
    from app.core.config import settings

    monkeypatch.setattr(settings, "groq_api_key", "g")
    monkeypatch.setattr(settings, "google_api_key", "k")
    monkeypatch.setattr(settings, "groq_model", "openai/gpt-oss-120b")
    monkeypatch.setattr(settings, "gemini_model", "gemini-x")
    monkeypatch.setattr(settings, "llm_primary", "gemini")
    assert llm.build_llm().names == ["gemini-x", "openai/gpt-oss-120b"]
    monkeypatch.setattr(settings, "llm_primary", "groq")
    assert llm.build_llm().names == ["openai/gpt-oss-120b", "gemini-x"]
    monkeypatch.setattr(settings, "google_api_key", "")
    assert llm.build_llm().names == ["openai/gpt-oss-120b"]  # one key is enough
    monkeypatch.setattr(settings, "groq_api_key", "")
    with pytest.raises(llm.LlmNotConfigured):
        llm.build_llm()


# ----- fallback between language models -----


class _Boom:
    def __init__(self, exc):
        self.exc = exc

    async def ainvoke(self, messages, *a, **k):
        raise self.exc


class _Ok:
    async def ainvoke(self, messages, *a, **k):
        return "ok"


@pytest.fixture(autouse=False)
def fresh_cooldown():
    llm._cooldown.clear()
    yield
    llm._cooldown.clear()


async def test_a_rate_limited_primary_falls_back_to_the_next_model(fresh_cooldown):
    chain = llm._Fallback([_Boom(RuntimeError("429 RESOURCE_EXHAUSTED")), _Ok()], ["a", "b"])
    assert await chain.ainvoke([]) == "ok"
    assert "a" in llm._cooldown  # and it is tried last for a while


async def test_a_resting_model_is_tried_after_the_healthy_one(fresh_cooldown):
    calls = []

    class Track(_Ok):
        def __init__(self, name):
            self.name = name

        async def ainvoke(self, messages, *a, **k):
            calls.append(self.name)
            return self.name

    llm._cooldown["a"] = time.monotonic() + 30
    chain = llm._Fallback([Track("a"), Track("b")], ["a", "b"])
    assert await chain.ainvoke([]) == "b"
    assert calls == ["b"]


async def test_when_every_model_fails_the_error_names_each_one(fresh_cooldown):
    chain = llm._Fallback(
        [_Boom(RuntimeError("429 quota")), _Boom(RuntimeError("503 overloaded"))], ["gem", "groq"]
    )
    with pytest.raises(llm.AllModelsFailed) as info:
        await chain.ainvoke([])
    assert info.value.failures == [("gem", "rate limit reached"), ("groq", "overloaded")]
    assert "gem: rate limit reached" in str(info.value)


def test_reasoning_effort_is_configurable(monkeypatch):
    from app.agent import llm as llm_module
    from app.core.config import settings

    monkeypatch.setattr(settings, "groq_api_key", "g")
    monkeypatch.setattr(settings, "google_api_key", "k")
    monkeypatch.setattr(settings, "groq_model", "openai/gpt-oss-20b")
    monkeypatch.setattr(settings, "gemini_model", "gemini-x")
    monkeypatch.setattr(settings, "groq_reasoning_effort", "medium")
    monkeypatch.setattr(settings, "gemini_reasoning_effort", "low")
    built = llm_module.build_llm()
    by_name = dict(zip(built.names, built.models, strict=True))
    assert by_name["openai/gpt-oss-20b"].reasoning_effort == "medium"
    assert by_name["gemini-x"].reasoning_effort == "low"


def test_the_prompt_says_to_act_on_orders_and_never_to_fake_a_preview():
    from app.agent.prompts import Profile, system_prompt

    text = system_prompt(Profile("A", "veg", [], "Pune", 500), False)
    assert "choose the best match yourself" in text  # an order request is acted on
    assert "just answered" in text  # a "yes" to an availability question is not a choice
    assert "Never write an order summary" in text  # the preview comes from the tool
