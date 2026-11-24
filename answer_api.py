import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class AnswerAPIError(Exception):
    """외부 API를 호출하거나 응답을 읽을 수 없는 경우."""


def api_config() -> tuple[str, str, str]:
    base_url = os.environ.get("ANSWER_API_BASE_URL", "").strip().rstrip("/")
    api_key = os.environ.get("ANSWER_API_KEY", "").strip()
    model = os.environ.get("ANSWER_API_MODEL", "").strip()
    if not all((base_url, api_key, model)):
        raise AnswerAPIError(
            "ANSWER_API_BASE_URL, ANSWER_API_KEY, ANSWER_API_MODEL을 설정해 주세요."
        )
    return base_url, api_key, model


def chat_completion(messages: list[dict]) -> str:
    """질문 분석과 답변 생성에서 공통으로 쓰는 OpenAI 호환 API 호출."""
    base_url, api_key, model = api_config()

    try:
        request = Request(
            f"{base_url}/chat/completions",
            data=json.dumps({"model": model, "messages": messages}, ensure_ascii=False).encode("utf-8"),
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=30) as response:
            payload = json.load(response)
        answer = payload["choices"][0]["message"]["content"]
    except HTTPError as error:
        raise AnswerAPIError(f"외부 API 요청이 실패했습니다 (HTTP {error.code}).") from None
    except (URLError, OSError):
        raise AnswerAPIError("외부 API에 연결하지 못했습니다.") from None
    except (ValueError, KeyError, IndexError, TypeError):
        raise AnswerAPIError("외부 API의 URL 또는 응답 형식을 확인해 주세요.") from None

    if not isinstance(answer, str) or not answer.strip():
        raise AnswerAPIError("외부 API가 빈 응답을 반환했습니다.")
    return answer.strip()
