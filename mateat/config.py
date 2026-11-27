"""Server-only settings. Never include key values in exceptions or responses."""

import os
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

from .models import ConfigurationError


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    provider: str = "miwork"
    model: str = "gpt-5.6-luna"
    api_key: SecretStr | None = Field(default=None, repr=False)
    base_url: str | None = None
    receipt_ocr_enabled: bool | None = None
    auth_mode: Literal["local", "miwork_jwt"] = "local"
    jwt_cookie_name: str = ""
    jwt_issuer: str = ""
    jwt_audience: str = ""
    jwt_public_jwk: str = Field(default="", repr=False)
    public_origin: str | None = None
    hub_origin: str | None = None
    api_token: SecretStr | None = Field(default=None, repr=False)
    state_db: Path = PROJECT_ROOT / "runtime" / "mateat.sqlite3"
    user_id: str = "demo-user"
    llm_timeout: float = Field(default=45, gt=0, le=180)
    ranking_mode: Literal["baseline", "weighted"] = "baseline"
    catalog_mode: Literal["demo", "reviewed"] = "demo"
    catalog_path: Path | None = None
    catalog_context_path: Path | None = None
    trace_path: Path | None = None
    review_registry_path: Path | None = None
    inventory_path: Path | None = None
    persistent_storage_path: Path | None = None
    actor_tokens_path: Path | None = None
    reviewer_ids: tuple[str,...] = ()
    max_review_age_days: int | None = Field(default=None,gt=0,le=3650)

    @field_validator("base_url", "public_origin", "hub_origin")
    @classmethod
    def validate_url(cls, value):
        if value is None:
            return None
        try:
            url = urlsplit(value)
            valid = (url.scheme == "https" or (url.scheme == "http" and url.hostname in {"localhost", "127.0.0.1", "::1"}))
            valid = valid and bool(url.hostname) and not (url.username or url.password or url.query or url.fragment)
            valid = valid and not any(c.isspace() or c in "\"'<>\\;" for c in value)
            _ = url.port
        except ValueError:
            valid = False
        if not valid:
            raise ValueError("Use an HTTPS URL without credentials, query, or fragment (loopback HTTP allowed)")
        return value.rstrip("/")

    @field_validator("public_origin", "hub_origin")
    @classmethod
    def origin_only(cls, value):
        if value is not None and urlsplit(value).path not in {"", "/"}:
            raise ValueError("Origin must not contain a path")
        return value

    @classmethod
    def from_env(cls):
        load_dotenv(PROJECT_ROOT / ".env", override=False)
        # Project decision: school gateway only. Old personal-provider settings are inert.
        provider = "miwork"
        data_root = Path(os.getenv("MATEAT_DATA_DIR", str(PROJECT_ROOT / "runtime")))
        if not data_root.is_absolute():
            data_root = PROJECT_ROOT / data_root
        state_db = Path(os.getenv("MATEAT_STATE_DB") or str(data_root / "mateat.sqlite3"))
        if not state_db.is_absolute():
            state_db = PROJECT_ROOT / state_db
        catalog_env = os.getenv("MATEAT_CATALOG_PATH", "").strip()
        catalog_path = Path(catalog_env) if catalog_env else None
        if catalog_path is not None and not catalog_path.is_absolute():
            catalog_path = PROJECT_ROOT / catalog_path
        def local_path(name,default=""):
            value=os.getenv(name,default).strip()
            if not value:return None
            path=Path(value)
            return path if path.is_absolute() else PROJECT_ROOT/path
        return cls(
            provider=provider,
            model=os.getenv("MATEAT_MIWORK_MODEL", "gpt-5.6-luna"),
            api_key=os.getenv("MINIAPP_LLM_API_KEY") or None,
            base_url=os.getenv("MINIAPP_LLM_BASE_URL") or None,
            receipt_ocr_enabled=os.getenv("MATEAT_RECEIPT_OCR_ENABLED", "false").strip().lower() == "true",
            auth_mode=os.getenv("MATEAT_AUTH_MODE", "local"),
            jwt_cookie_name=os.getenv("MINIAPP_AUTH_JWT_COOKIE_NAME", ""),
            jwt_issuer=os.getenv("MINIAPP_AUTH_JWT_ISSUER", ""),
            jwt_audience=os.getenv("MINIAPP_AUTH_JWT_AUDIENCE", ""),
            jwt_public_jwk=os.getenv("MINIAPP_AUTH_JWT_PUBLIC_JWK", ""),
            public_origin=os.getenv("MATEAT_PUBLIC_ORIGIN") or None,
            hub_origin=os.getenv("MINIAPP_HUB_URL") or None,
            api_token=os.getenv("MATEAT_API_TOKEN") or None,
            state_db=state_db,
            user_id=os.getenv("MATEAT_USER_ID", "demo-user"),
            llm_timeout=float(os.getenv("MATEAT_LLM_TIMEOUT", "45")),
            ranking_mode=os.getenv("MATEAT_RANKING_MODE", "baseline"),
            catalog_mode=os.getenv("MATEAT_CATALOG_MODE", "demo"),
            catalog_path=catalog_path,
            catalog_context_path=local_path("MATEAT_CATALOG_CONTEXT_PATH"),
            trace_path=local_path("MATEAT_TRACE_PATH", str(data_root / "requests.jsonl")),
            review_registry_path=local_path("MATEAT_REVIEW_REGISTRY", str(data_root / "reviews.sqlite3")),
            inventory_path=local_path("MATEAT_INVENTORY_DB", str(data_root / "inventory.sqlite3")),
            persistent_storage_path=data_root if os.getenv('MATEAT_REQUIRE_PERSISTENT_STORAGE', 'false').lower() == 'true' else None,
            actor_tokens_path=local_path("MATEAT_ACTOR_TOKENS"),
            reviewer_ids=tuple(x.strip() for x in os.getenv("MATEAT_REVIEWER_IDS","").split(",") if x.strip()),
            max_review_age_days=int(os.environ["MATEAT_REVIEW_MAX_DAYS"]) if os.getenv("MATEAT_REVIEW_MAX_DAYS","").strip() else None,
        )

    @property
    def llm_ready(self) -> bool:
        return self.provider == "miwork" and bool(self.api_key and self.api_key.get_secret_value().strip()) and bool(self.model.strip()) and bool(self.base_url)

    @property
    def receipt_ocr_ready(self) -> bool:
        enabled = self.receipt_ocr_enabled is True
        return self.llm_ready and enabled

    def chat_model_options(self) -> dict:
        self.require_llm()
        return {"model": self.model, "api_key": self.api_key.get_secret_value(),
                "base_url": self.base_url, "timeout": self.llm_timeout, "max_retries": 1}

    def require_llm(self) -> None:
        if self.provider != 'miwork':
            raise ConfigurationError('이 프로젝트는 학교 MiWork 게이트웨이만 사용합니다.')
        if not self.llm_ready:
            raise ConfigurationError("MiWork AI 설정이 필요합니다. MINIAPP_LLM_BASE_URL·MINIAPP_LLM_API_KEY와 모델 접근 권한을 확인해 주세요.")
