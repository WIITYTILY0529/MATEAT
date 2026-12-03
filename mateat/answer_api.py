import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class AnswerAPIError(Exception):
    """외부 API를 호출하거나 응답을 읽을 수 없는 경우."""


def api_config() -> tuple[str, str, str]:
    hub_url = os.environ.get("MINIAPP_LLM_BASE_URL", "").strip().rstrip("/")
    hub_key = os.environ.get("MINIAPP_LLM_API_KEY", "").strip()
    if hub_url and hub_key:
        base_url = hub_url if hub_url.endswith("/v1") else f"{hub_url}/v1"
        api_key = hub_key
    else:
        base_url = os.environ.get("ANSWER_API_BASE_URL", "").strip().rstrip("/")
        api_key = os.environ.get("ANSWER_API_KEY", "").strip()
    model = os.environ.get("ANSWER_API_MODEL", "").strip()
    if not all((base_url, api_key, model)):
        raise AnswerAPIError(
            "ANSWER_API_BASE_URL, ANSWER_API_KEY, ANSWER_API_MODEL을 설정해 주세요."
        )
    return base_url, api_key, model


def completion_message(messages: list[dict], *, timeout=30, **options) -> dict:
    """OpenAI 호환 응답에서 도구 호출을 포함한 메시지를 반환합니다."""
    base_url, api_key, model = api_config()

    try:
        request = Request(
            f"{base_url}/chat/completions",
            data=json.dumps({"model": model, "messages": messages, **options}, ensure_ascii=False).encode("utf-8"),
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=timeout) as response:
            payload = json.load(response)
        message = payload["choices"][0]["message"]
        if not isinstance(message, dict):
            raise ValueError("Invalid message")
        calls = message.get("tool_calls")
        content = message.get("content")
        if calls is not None and (not isinstance(calls, list) or any(
            not isinstance(call, dict)
            or not isinstance(call.get("id"), str)
            or call.get("type") != "function"
            or not isinstance(call.get("function"), dict)
            or not isinstance(call["function"].get("name"), str)
            or not isinstance(call["function"].get("arguments"), str)
            for call in calls
        )):
            raise ValueError("Invalid tool calls")
        if content is not None and not isinstance(content, str):
            raise ValueError("Invalid message content")
        return message
    except HTTPError as error:
        raise AnswerAPIError(f"외부 API 요청이 실패했습니다 (HTTP {error.code}).") from None
    except (URLError, OSError):
        raise AnswerAPIError("외부 API에 연결하지 못했습니다.") from None
    except (ValueError, KeyError, IndexError, TypeError):
        raise AnswerAPIError("외부 API의 URL 또는 응답 형식을 확인해 주세요.") from None

def chat_completion(messages: list[dict]) -> str:
    answer = completion_message(messages).get("content")
    if not isinstance(answer, str) or not answer.strip():
        raise AnswerAPIError("외부 API가 빈 응답을 반환했습니다.")
    return answer.strip()
