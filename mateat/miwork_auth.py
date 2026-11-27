"""Verify MiWork's managed-domain identity cookie using its injected public JWK.

No signing keys, credential issuance, OIDC redirects, or platform API calls.
Hub ForwardAuth remains responsible for platform access policy.
"""
import json

import jwt

from .auth import AuthenticatedActor, AuthenticationConfiguration, AuthenticationRequired


class MiWorkJWTAuthenticator:
    def __init__(self, settings):
        self.settings = settings

    def authenticate(self, token):
        config = self.settings
        try:
            if not all((config.jwt_cookie_name, config.jwt_issuer, config.jwt_audience, config.jwt_public_jwk)):
                raise ValueError()
            if len(config.jwt_public_jwk) > 32_000:
                raise ValueError()
            jwk = json.loads(config.jwt_public_jwk)
            if (jwk.get("kty") != "RSA" or not jwk.get("kid") or
                    jwk.get("alg", "RS256") != "RS256" or jwk.get("use", "sig") != "sig" or
                    ("key_ops" in jwk and "verify" not in jwk["key_ops"]) or
                    any(k in jwk for k in ("d", "p", "q", "dp", "dq", "qi"))):
                raise ValueError()
            key = jwt.PyJWK.from_dict(jwk, algorithm="RS256").key
            if key.key_size < 2048:
                raise ValueError()
        except (ValueError, TypeError, AttributeError, jwt.PyJWTError):
            raise AuthenticationConfiguration() from None
        try:
            if not token or len(token) > 16_000:
                raise ValueError()
            header = jwt.get_unverified_header(token)
            if header.get("alg") != "RS256" or header.get("kid") != jwk["kid"] or header.get("crit"):
                raise ValueError()
            claims = jwt.decode(token, key, algorithms=["RS256"], issuer=config.jwt_issuer,
                                audience=config.jwt_audience,
                                options={"require": ["iss", "aud", "exp", "nbf", "iat", "sub", "jti"]})
            if not isinstance(claims["jti"], str) or not claims["jti"].strip():
                raise ValueError()
            if any(type(claims[k]) is not int for k in ("exp", "nbf", "iat")):
                raise ValueError()
            if claims["exp"] <= max(claims["iat"], claims["nbf"]):
                raise ValueError()
            # Application roles come only from operator configuration, never JWT role claims.
            actor = AuthenticatedActor(user_id=claims["sub"],
                                       roles={"reviewer"} if claims["sub"] in config.reviewer_ids else set())
            return actor
        except (ValueError, TypeError, jwt.PyJWTError):
            raise AuthenticationRequired() from None
