"""School MiWork gateway adapter using its OpenAI-compatible transport format."""

import json
from typing import Protocol

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from .config import Settings
from .models import Intent, ModelUnavailable
from .prompts import ANSWER_PROMPT, INTENT_PROMPT
from .answer_guard import GroundedExplanation, answer_facts


class LanguageModel(Protocol):
    mode: str

    def interpret(self, message: str, context: dict) -> Intent: ...

    def answer(self, question: str, facts: dict) -> GroundedExplanation: ...


class MiWorkModel:
    mode = "miwork"

    def __init__(self, settings: Settings, *, http_client=None):
        settings.require_llm()
        self.mode = settings.provider
        self._model = ChatOpenAI(**settings.chat_model_options(), http_client=http_client)
        self._interpreter = self._model.with_structured_output(Intent, method="function_calling")
        self._answerer = self._model.with_structured_output(GroundedExplanation, method="function_calling")

    def interpret(self, message: str, context: dict) -> Intent:
        try:
            result = self._interpreter.invoke([
                SystemMessage(content=INTENT_PROMPT),
                HumanMessage(content="참고 상태(JSON):\n" + json.dumps(context, ensure_ascii=False)),
                HumanMessage(content=message),
            ])
            return result if isinstance(result, Intent) else Intent.model_validate(result)
        except Exception:
            # Provider errors may contain request bodies and credentials. Do not expose them.
            raise ModelUnavailable("LLM 요청에 실패했습니다. 키·모델 접근 권한·연결 상태를 로컬에서 확인해 주세요.") from None

    def answer(self, question: str, facts: dict) -> GroundedExplanation:
        try:
            evidence = answer_facts(facts)
            result = self._answerer.invoke([
                SystemMessage(content=ANSWER_PROMPT),
                HumanMessage(content="인용 가능한 현재 사실(JSON):\n" + json.dumps(evidence, ensure_ascii=False)),
                HumanMessage(content=question),
            ])
            return result if isinstance(result, GroundedExplanation) else GroundedExplanation.model_validate(result)
        except Exception:
            raise ModelUnavailable("조리 설명을 생성하지 못했습니다. 잠시 후 다시 시도해 주세요.") from None
