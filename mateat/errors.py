"""에이전트에서 쓰는 예외. 종류에 따라 HTTP 상태 코드가 달라집니다."""


class AgentError(RuntimeError):
    """모델 또는 에이전트 루프가 정상 응답을 만들지 못한 경우 (HTTP 502)."""


class ConfigError(RuntimeError):
    """서버 설정 문제, 예: API 키 없음 (HTTP 503)."""


class InputError(ValueError):
    """클라이언트 요청 형식 오류 (HTTP 400)."""


class ToolError(ValueError):
    """도구 호출이 잘못되어 모델에 되돌려 줄 오류."""
