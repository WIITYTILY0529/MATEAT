"""Injectable server authentication boundary; local token remains the default."""
from hmac import compare_digest
from typing import Literal
from pydantic import Field,field_validator
from .models import Contract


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


class LocalTokenAuthenticator:
    def __init__(self,settings):self.settings=settings

    def authenticate(self,token):
        configured=self.settings.api_token
        if configured is None or len(configured.get_secret_value())<16:raise AuthenticationConfiguration()
        if token is None or not compare_digest(token.encode(),configured.get_secret_value().encode()):raise AuthenticationRequired()
        return AuthenticatedActor(user_id=self.settings.user_id,roles={"reviewer"} if self.settings.user_id in self.settings.reviewer_ids else set())
