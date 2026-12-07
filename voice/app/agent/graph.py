"""Conversation workflow as a LangGraph state machine.

    START ──(no customer text yet)──▶ greet ──▶ END
      └────(customer spoke)────────▶ understand ──▶ decide ──▶ END

Each customer turn runs the graph once. `understand` calls the analyzer (LLM);
`decide` is deterministic, so the agent never improvises order details.

The opening line reads items, amount AND delivery address (in short sentences with pauses), so a single
"yes" confirms the order:

    confirm_order ──yes───────────────────────────────────────────────▶ ✅ confirmed
         ├─ change address ─▶ collect_address ─▶ confirm_address ─yes─▶ ✅ confirmed
         ├─ plain "no" ─▶ clarify_no ("cancel, or change the address?")
         └─ "change my number" ─▶ politely pointed to the website (not done on the call), then on with the call

Once the customer has agreed, the agent never asks them to confirm again.
Outcomes: confirmed · cancelled · callback · wrong_number · unreachable
"""

import operator
import re
import time
from functools import lru_cache
from typing import Annotated, Any, Literal, TypedDict

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph

from ..orvello import OrderInfo
from . import script
from .analyzer import Analyzer, TurnAnalysis

Stage = Literal["greeting", "confirm_order", "clarify_no", "confirm_address", "collect_address", "done"]
Outcome = Literal["confirmed", "cancelled", "callback", "wrong_number", "unreachable"]

MAX_UNCLEAR = 2
_EXPLICIT_CANCEL = re.compile(
    r"(cancel|کینسل|منسوخ|don'?t want|nahi chahiye|nahin chahiye|نہیں چاہیے|mat bhej|نہ بھیج)", re.I
)


class CallState(TypedDict, total=False):
    order: OrderInfo
    store: str
    lang: str
    gender: str
    recorded: bool              # the call is recorded — the greeting says so
    stage: Stage
    customer_text: str | None
    analysis: TurnAnalysis | None
    reply: str
    outcome: Outcome | None
    new_address: str | None
    agreed: bool                # customer already said yes to the order
    unclear_count: int
    llm_ms: int
    history: Annotated[list[dict[str, str]], operator.add]


def _route(state: CallState) -> str:
    return "understand" if state.get("customer_text") else "greet"


def _script(state: CallState):
    return script.for_language(state.get("lang", "en"), state.get("gender", "male"))


async def greet(state: CallState) -> dict[str, Any]:
    line = _script(state).greeting(state["order"], state["store"], recorded=state.get("recorded", False))
    return {"stage": "confirm_order", "reply": line, "unclear_count": 0, "agreed": False,
            "history": [{"role": "agent", "text": script.plain(line)}]}


async def understand(state: CallState, config: RunnableConfig) -> dict[str, Any]:
    analyzer: Analyzer = config["configurable"]["analyzer"]
    text = state["customer_text"] or ""
    last_agent = next((h["text"] for h in reversed(state.get("history", [])) if h["role"] == "agent"), "")
    started = time.perf_counter()
    analysis = await analyzer.analyze(
        order=state["order"], stage=state["stage"], last_agent_line=last_agent, customer_text=text,
        lang=state.get("lang", "en"),
    )
    return {
        "analysis": analysis,
        "llm_ms": int((time.perf_counter() - started) * 1000),
        "history": [{"role": "customer", "text": text}],
    }


def _finish(state: CallState, outcome: Outcome, **extra: Any) -> dict[str, Any]:
    return {"stage": "done", "outcome": outcome, "reply": _script(state).CLOSING[outcome], **extra}


def _confirmed(state: CallState, before: str = "", **extra: Any) -> dict[str, Any]:
    done = _finish(state, "confirmed", **extra)
    done["reply"] = f"{before} {done['reply']}".strip()
    return done


async def decide(state: CallState) -> dict[str, Any]:
    a = state["analysis"] or TurnAnalysis(intent="unclear")
    stage = state["stage"]
    text = state["customer_text"] or ""
    lines = _script(state)
    agreed = bool(state.get("agreed")) or (
        stage == "confirm_order"
        and (a.intent == "confirm" or a.agrees and a.intent in ("change_phone", "change_address"))
    )
    state = {**state, "agreed": agreed}

    update: dict[str, Any]
    if a.intent == "wrong_person":
        update = _finish(state, "wrong_number")
    elif a.intent == "callback_later":
        update = _finish(state, "callback")
    elif a.intent == "cancel" and stage == "confirm_order" and not _EXPLICIT_CANCEL.search(text):
        # The question included the address, so a bare "no" could mean either — ask which.
        update = {"stage": "clarify_no", "reply": lines.clarify_no()}
    elif a.intent == "cancel" and stage == "confirm_address" and not _EXPLICIT_CANCEL.search(text):
        update = {"stage": "collect_address", "reply": lines.ask_new_address()}  # the new address was misheard
    elif a.intent == "cancel":
        update = _finish(state, "cancelled")
    elif a.intent == "change_address" or stage == "collect_address" and a.new_address:
        if a.new_address:
            update = {"stage": "confirm_address", "new_address": a.new_address,
                      "reply": lines.read_back_new_address(a.new_address)}
        else:
            update = {"stage": "collect_address", "reply": lines.ask_new_address()}
    elif a.intent == "change_phone":
        # Not something the confirmation call does — point them to the website, then carry on.
        redirect = lines.phone_redirect()
        update = _confirmed(state, redirect) if agreed else {"reply": f"{redirect} {lines.reask(stage)}"}
    elif a.intent == "confirm" and stage in ("confirm_order", "confirm_address", "clarify_no"):
        update = _confirmed(state)
    elif a.intent == "hold":
        update = {"reply": lines.hold()}  # wait for the rest; not counted as unclear
    elif a.intent == "question":
        update = {"reply": f"{lines.speakable(a.answer or '')} {lines.reask(stage)}".strip()}
    else:
        unclear = state.get("unclear_count", 0) + 1
        update = _finish(state, "unreachable") if unclear >= MAX_UNCLEAR else {"reply": lines.not_understood(stage)}
        update["unclear_count"] = unclear

    if a.intent != "unclear" and "unclear_count" not in update:
        update["unclear_count"] = 0
    update["agreed"] = agreed
    update["customer_text"] = None
    update["history"] = [{"role": "agent", "text": script.plain(update["reply"])}]
    return update


@lru_cache(maxsize=1)
def build_graph():
    """Compiled once and shared: the graph is stateless (each call passes its own state in)."""
    g = StateGraph(CallState)
    g.add_node("greet", greet)
    g.add_node("understand", understand)
    g.add_node("decide", decide)
    g.add_conditional_edges(START, _route, {"greet": "greet", "understand": "understand"})
    g.add_edge("greet", END)
    g.add_edge("understand", "decide")
    g.add_edge("decide", END)
    return g.compile()


class Conversation:
    """Holds one call's state and advances it one turn at a time."""

    def __init__(
        self, order: OrderInfo, store: str, analyzer: Analyzer, graph=None, lang: str = "en", gender: str = "male",
        recorded: bool = False,
    ):
        self.graph = graph or build_graph()
        self.analyzer = analyzer
        self.state: CallState = {
            "order": order, "store": store, "lang": lang, "gender": gender, "recorded": recorded,
            "stage": "greeting", "history": [],
        }

    @property
    def done(self) -> bool:
        return self.state.get("stage") == "done"

    @property
    def lang(self) -> str:
        return self.state.get("lang", "en")

    async def start(self) -> str:
        self.state = await self.graph.ainvoke(self.state, {"configurable": {"analyzer": self.analyzer}})
        return self.state["reply"]

    async def reply_to(self, customer_text: str, lang: str | None = None) -> str:
        """`lang` switches the agent to the customer's language for this and later turns."""
        self.state = await self.graph.ainvoke(
            {**self.state, "customer_text": customer_text, "lang": lang or self.lang},
            {"configurable": {"analyzer": self.analyzer}},
        )
        return self.state["reply"]
