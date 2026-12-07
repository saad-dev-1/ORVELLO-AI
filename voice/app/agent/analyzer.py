"""Understands what the customer just said.

`GroqAnalyzer` uses an LLM (LangChain + Groq) with structured output.
`RuleAnalyzer` is a keyword fallback so the pipeline still works without a Groq key (and in tests).
Both handle English, Urdu script and Roman Urdu.
"""

import logging
import re
from typing import Literal, Protocol

from pydantic import BaseModel, Field

from ..orvello import OrderInfo

log = logging.getLogger("orvello.analyzer")

Intent = Literal[
    "confirm", "cancel", "change_address", "change_phone", "question", "callback_later", "wrong_person", "hold",
    "unclear",
]


class TurnAnalysis(BaseModel):
    intent: Intent = Field(description="What the customer wants, given the question they were just asked.")
    agrees: bool = Field(
        default=False,
        description="True when the customer ALSO accepts the order while asking for a change "
        "(\"yes, but change my number\", \"haan theek hai, bas address badalna hai\").",
    )
    new_address: str | None = Field(
        default=None,
        description=(
            "Full new delivery address if the customer gave one, written in English letters the way it would "
            "appear on a Pakistani parcel label. Fix obvious speech-to-text misspellings of common words and "
            "place names (Galuni/Qaluni → Colony, Pilal → Bilal, Goldberg → Gulberg). Never invent or change "
            "house, street or plot numbers."
        ),
    )
    answer: str | None = Field(
        default=None,
        description=(
            "Only for intent=question: a short, polite answer (1-2 sentences) in the language given in the "
            "instructions. A statement only, never a question: the agent asks its own question right after it."
        ),
    )


class Analyzer(Protocol):
    name: str

    async def analyze(
        self, *, order: OrderInfo, stage: str, last_agent_line: str, customer_text: str, lang: str = "en"
    ) -> TurnAnalysis: ...


SYSTEM_PROMPT = """You are the understanding module of a phone agent for {store}, a Pakistani online store.
The agent is calling a customer to confirm a Cash on Delivery order. Customers answer in English, Urdu,
Roman Urdu or a mix ("haan ji confirm kar do", "nahi cancel kar do"), and speech-to-text may contain mistakes.

Order: {order_number} · {items} · total Rs {total} · deliver to {address}, {city} · phone {phone}.
Current step: {stage_help}

Read the customer's WHOLE reply before deciding: people start with filler ("hmm", "acha", "well") or change
their mind mid-sentence ("yes... actually no, cancel it"). The final decision in the reply wins.

Intents:
- confirm: any agreement. Pakistani customers agree with: yes, ji, jee, haan, haan ji, haan bhai, ji bilkul,
  theek hai, okay, okay ji, sure, kar do / kar dein, bhej do / bhej dein, chalo, done, correct, sahi hai,
  and also "thank you" / "thanks" / "shukriya" / "JazakAllah" said in reply to the agent's question.
- cancel: no / nahi / nahi chahiye / cancel kar do / mat bhejo / galti se order hua
- change_address: wants delivery at a different address (put it in new_address if given)
- change_phone: wants to change their phone number / contact details (the agent can't do it on the call)
- question: asks something (delivery time, price, returns, "what is my address?", "please confirm my address
  first" = wants to HEAR the address on file, not change it). Put a short answer in `answer`, {answer_style}.
  Facts: delivery 2-5 working days, pay cash to the rider, free delivery over Rs 3,000, 7-day returns.
- callback_later: busy, call later, driving
- wrong_person: says they did not order / wrong number / not {name}
- hold: asks the agent to wait, or the reply is clearly cut off mid-sentence ("I'd like to update my", "haan
  lekin"), so they are still talking
- unclear: noise, unrelated, cannot tell

Set agrees=true when the customer accepts the order AND asks for a change in the same reply.
When the agent read back a NEW address and the customer says "no / galat hai", that means it should be said
again (change_address), not cancel.

Never invent order details."""

STAGE_HELP = {
    "confirm_order": "the agent read the order (items, amount, delivery address) and asked whether to confirm it.",
    "clarify_no": "the customer said no; the agent asked whether they want to cancel or change the delivery address.",
    "confirm_address": "the agent read back the customer's NEW address and asked if it is correct.",
    "collect_address": "the agent asked the customer to say their new address.",
}

LANGUAGE = {
    "en": {"answer_style": "in simple English"},
    "ur": {
        "answer_style": (
            "in simple, natural Urdu script with numbers as Urdu words, never digits (e.g. delivery: "
            "\"آپ کا آرڈر دو سے پانچ ورکنگ دن میں پہنچ جائے گا۔\")"
        )
    },
}


class GroqAnalyzer:
    name = "groq"

    def __init__(self, api_key: str, model: str, store: str):
        from langchain_groq import ChatGroq

        self.store = store
        # json_schema = Groq's constrained decoding, so the reply is always valid JSON for TurnAnalysis.
        # reasoning_effort=low: gpt-oss thinks less on this simple task → fewer tokens, lower latency.
        extra = {"reasoning_effort": "low"} if model.startswith("openai/gpt-oss") else {}
        self._llm = ChatGroq(
            # timeout: a stalled request must not leave the customer in silence; the keyword fallback takes over.
            api_key=api_key, model=model, temperature=0, max_tokens=600, max_retries=1, timeout=8, **extra
        ).with_structured_output(TurnAnalysis, method="json_schema")
        self._fallback = RuleAnalyzer()

    async def analyze(
        self, *, order: OrderInfo, stage: str, last_agent_line: str, customer_text: str, lang: str = "en"
    ) -> TurnAnalysis:
        items = ", ".join(f"{i.name} x{i.quantity}" for i in order.items) or "items"
        system = SYSTEM_PROMPT.format(
            store=self.store,
            order_number=order.order_number,
            items=items,
            total=f"{order.total:,}",
            address=" ".join(order.address.split()),
            city=order.city,
            phone=order.phone,
            stage_help=STAGE_HELP.get(stage, stage),
            name=order.first_name,
            **LANGUAGE.get(lang, LANGUAGE["en"]),
        )
        messages = [
            ("system", system),
            ("user", f'Agent said: "{last_agent_line}"\nCustomer replied: "{customer_text}"'),
        ]
        for attempt in (1, 2):
            try:
                result = await self._llm.ainvoke(messages)
                return result if isinstance(result, TurnAnalysis) else TurnAnalysis.model_validate(result)
            except Exception as exc:  # a malformed reply or a network blip must not break the call
                log.warning("Groq analysis failed (attempt %d): %s", attempt, str(exc)[:200])
        return await self._fallback.analyze(
            order=order, stage=stage, last_agent_line=last_agent_line, customer_text=customer_text, lang=lang
        )


class RuleAnalyzer:
    """Keyword matching for English, Urdu script and Roman Urdu (used without a Groq key, and in tests)."""

    name = "rules"

    _WRONG = re.compile(r"(غلط نمبر|wrong number|maine order nahi|میں نے آرڈر نہیں)", re.I)
    _CALLBACK = re.compile(r"(بعد میں|baad mein|busy|مصروف|later)", re.I)
    _ADDRESS = re.compile(r"(ایڈریس|پتہ|address|pata)", re.I)
    _CANCEL = re.compile(
        r"(نہیں|نہی|کینسل|منسوخ|\bnahi\b|\bnahin\b|\bnai\b|\bno\b|cancel|mat bhej|don'?t want)", re.I
    )
    _CONFIRM = re.compile(
        r"(جی|ہاں|ہان|ٹھیک|درست|صحیح|کنفرم|بھیج|شکریہ|بالکل|\bji\b|\bjee\b|haan|\bhan\b|theek|thik|\byes\b|"
        r"\byeah\b|\bsure\b|\bok(ay)?\b|go ahead|confirm|correct|\bright\b|sahi|thank|shukriya|bilkul|chalo|"
        r"\bdone\b|kar do|kar dein|bhej do|bhej dein)",
        re.I,
    )
    _PHONE = re.compile(r"(number|phone|mobile|contact|نمبر|فون|موبائل)", re.I)
    _CHANGE = re.compile(r"(change|different|another|new|update|badal|بدل|تبدیل|دوسرا|دوسرے|نیا)", re.I)
    _QUESTION = re.compile(r"(کب|کتنے|کیسے|kab|kitne|\bwhen\b|\bhow\b|\?|؟)", re.I)
    _HOLD = re.compile(
        r"^\W*((please|hold on|wait|just|a|one|second|sec|minute|moment|ek|ruk(ein|o)|ایک|منٹ|رکیں)\W*)+$", re.I
    )
    _ANSWER = {
        "en": "Your order will arrive in two to five working days, and you pay the rider in cash.",
        "ur": "آپ کا آرڈر دو سے پانچ دن میں پہنچ جائے گا اور ادائیگی رائیڈر کو نقد کرنی ہے۔",
    }

    async def analyze(
        self, *, order: OrderInfo, stage: str, last_agent_line: str, customer_text: str, lang: str = "en"
    ) -> TurnAnalysis:
        text = customer_text.strip()
        if not text:
            return TurnAnalysis(intent="unclear")
        if self._HOLD.search(text):
            return TurnAnalysis(intent="hold")
        if self._PHONE.search(text) and self._CHANGE.search(text):
            return TurnAnalysis(intent="change_phone", agrees=bool(self._CONFIRM.search(text)))
        if stage == "collect_address":
            return TurnAnalysis(intent="change_address", new_address=text) if len(text) >= 8 else TurnAnalysis(intent="unclear")
        if self._WRONG.search(text):
            return TurnAnalysis(intent="wrong_person")
        if self._CALLBACK.search(text):
            return TurnAnalysis(intent="callback_later")
        if self._ADDRESS.search(text) and (self._CANCEL.search(text) or self._CHANGE.search(text)):
            return TurnAnalysis(intent="change_address", agrees=bool(self._CONFIRM.search(text)))
        if stage == "clarify_no" and self._ADDRESS.search(text):
            return TurnAnalysis(intent="change_address")
        if self._CANCEL.search(text):
            return TurnAnalysis(intent="cancel")
        if self._CONFIRM.search(text):
            return TurnAnalysis(intent="confirm")
        if self._QUESTION.search(text):
            return TurnAnalysis(intent="question", answer=self._ANSWER.get(lang, self._ANSWER["en"]))
        return TurnAnalysis(intent="unclear")
