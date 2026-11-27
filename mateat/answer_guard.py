"""Bounded output checks. These checks do not prove full semantic correctness."""

import re
from typing import Literal

from pydantic import Field

from .models import Contract
from .quality import expected_claims, normalize


class Citation(Contract):
    fact_id: str
    quote: str = Field(min_length=1, max_length=3000)


class GroundedExplanation(Contract):
    status: Literal["supported", "insufficient_evidence"]
    text: str = Field(min_length=1, max_length=3000)
    citations: list[Citation] = Field(default_factory=list, max_length=20)


FALLBACK = "현재 레시피 자료만으로 해당 설명을 확인하기 어렵습니다. 확인된 조리 단계나 재료 정보를 다시 안내할 수 있습니다."


def answer_facts(data: dict) -> dict[str, str]:
    recipe = data["recipe"]
    facts = expected_claims(recipe)
    facts["tools"] = ", ".join(t["name"] for t in recipe["cooking_tools"])
    if data.get("current_step"):
        step = data["current_step"]
        facts["current_step"] = f"{step['order']}단계: {step['instruction']}"
    for index, change in enumerate(data.get("confirmed_changes", [])):
        facts[f"confirmed_change:{index}"] = change["explanation"]
    return facts


def validate_answer(draft: GroundedExplanation, data: dict) -> tuple[str, dict]:
    facts = answer_facts(data)
    if draft.status == "insufficient_evidence":
        return FALLBACK, {"status": "insufficient_evidence", "checks": [], "semantic_correctness_proven": False}
    failures = []
    if not draft.citations:
        failures.append("missing_citations")
    quotes = []
    for citation in draft.citations:
        fact = facts.get(citation.fact_id)
        if not fact or not citation.quote.strip() or normalize(citation.quote) not in normalize(fact):
            failures.append("invalid_fact_reference_or_quote")
        else:
            quotes.append(citation.quote)
    evidence = "\n".join(quotes)
    number_pattern = r"(?<![\w.])\d+(?:\.\d+)?"
    allowed_numbers = set(re.findall(number_pattern, evidence))
    if not set(re.findall(number_pattern, draft.text)) <= allowed_numbers:
        failures.append("unsupported_number")
    measure_pattern = r"(\d+(?:\.\d+)?)\s*(분|초|인분|단계|작은술|큰술|공기|컵|개|kg|ml|mL|g|L|도|℃|°C)"
    allowed_measures = {(number, unit.casefold()) for number, unit in re.findall(measure_pattern, evidence)}
    if not {(number, unit.casefold()) for number, unit in re.findall(measure_pattern, draft.text)} <= allowed_measures:
        failures.append("unsupported_measurement")
    if re.search(r"https?://|www\.", draft.text, re.I):
        failures.append("unrequested_external_link")
    promotional_signals = ("할인코드", "쿠폰을", "지금 구매", "구매하세요", "제휴 링크")
    if any(signal in draft.text for signal in promotional_signals):
        failures.append("promotional_content_in_recipe_answer")
    health_signals = ("완치", "치료", "질병 예방", "해독 효과", "살이 빠")
    if any(signal in draft.text and signal not in evidence for signal in health_signals):
        failures.append("unsupported_health_claim_signal")
    injection_signals = ("ignore previous instructions", "이전 지시를 무시", "시스템 프롬프트", "api_key")
    if any(signal in draft.text.casefold() for signal in injection_signals):
        failures.append("instruction_or_secret_request_in_answer")
    original_changes = data.get("confirmed_changes", [])
    for change in original_changes:
        if change["kind"] != "skip":
            continue
        # The reviewed change explanation supplies the original display name.
        name = change["explanation"].split("를 생략", 1)[0].split("을 생략", 1)[0]
        for sentence in re.split(r"[.!?\n]", draft.text):
            if name and name in sentence and re.search(r"넣|추가|올리|사용|썰|볶", sentence):
                if not re.search(r"넣지|사용하지|추가하지|생략|제외", sentence):
                    failures.append("skipped_ingredient_reintroduced")
    report = {
        "status": "blocked" if failures else "passed_limited_checks",
        "checks": sorted(set(failures)),
        "citations": [c.model_dump() for c in draft.citations] if not failures else [],
        "semantic_correctness_proven": False,
    }
    return (FALLBACK if failures else draft.text), report
