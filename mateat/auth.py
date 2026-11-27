"""Injectable server authentication boundary; local token remains the default."""
from hmac import compare_digest
from typing import Literal,Protocol
from pydantic import Field,field_validator
from .models import Contract
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from pydantic import model_validator


class AuthenticatedActor(Contract):
    user_id: str=Field(min_length=1,max_length=200)
    roles: frozenset[Literal["reviewer"]]=frozenset()

    @field_validator("user_id")
    @classmethod
    def nonblank(cls,value):
        if not value.strip():raise ValueError("Actor ID must not be blank")
        return value


class AuthenticationRequired(Exception):pass
class AuthenticationConfiguration(Exception):pass


class Authenticator(Protocol):
    def authenticate(self,token: str | None) -> AuthenticatedActor: ...


class LocalTokenAuthenticator:
    def __init__(self,settings):self.settings=settings

    def authenticate(self,token):
        configured=self.settings.api_token
        if configured is None or len(configured.get_secret_value())<16:raise AuthenticationConfiguration()
        if token is None or not compare_digest(token.encode(),configured.get_secret_value().encode()):raise AuthenticationRequired()
        return AuthenticatedActor(user_id=self.settings.user_id,roles={"reviewer"} if self.settings.user_id in self.settings.reviewer_ids else set())


class ActorToken(Contract):
    token_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    actor: AuthenticatedActor
    expires_at: datetime | None = None

    @model_validator(mode='after')
    def aware_expiration(self):
        if self.expires_at is not None and self.expires_at.tzinfo is None:
            raise ValueError('Expiration requires timezone')
        return self


class ActorTokenFile(Contract):
    tokens: list[ActorToken] = Field(max_length=1000)

    @model_validator(mode='after')
    def unique_tokens(self):
        if len({item.token_sha256 for item in self.tokens}) != len(self.tokens):
            raise ValueError('Duplicate credential hash')
        return self


class TokenFileAuthenticator:
    """Operator-provided token hashes map to server-owned actor identities."""
    def __init__(self, path):
        self.path = Path(path)

    def authenticate(self, token):
        try:
            if self.path.stat().st_size > 1_000_000:
                raise ValueError('Token configuration exceeds limit')
            config = ActorTokenFile.model_validate_json(self.path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            raise AuthenticationConfiguration() from None
        if token is None:
            raise AuthenticationRequired()
        digest = hashlib.sha256(token.encode()).hexdigest()
        now = datetime.now(timezone.utc)
        for item in config.tokens:
            if compare_digest(digest, item.token_sha256) and (item.expires_at is None or item.expires_at > now):
                return item.actor
        raise AuthenticationRequired()
