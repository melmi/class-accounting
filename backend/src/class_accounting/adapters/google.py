import base64
import hashlib
from dataclasses import dataclass
from urllib.parse import urlencode

import requests
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import Request
from google.oauth2 import id_token

from class_accounting.application.ports import Identity, SignInAttempt
from class_accounting.domain.errors import NotAllowed, SignInProblem

_AUTHORIZE = "https://accounts.google.com/o/oauth2/v2/auth"
_TOKEN = "https://oauth2.googleapis.com/token"


def _not_confirmed() -> NotAllowed:
    return NotAllowed(
        "Google could not confirm this sign-in. Please try again.", SignInProblem.NOT_CONFIRMED
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class GoogleIdentityProvider:
    """Google sign-in with the authorization code flow and PKCE."""

    client_id: str
    client_secret: str
    redirect_uri: str

    def authorization_url(self, attempt: SignInAttempt) -> str:
        digest = hashlib.sha256(attempt.code_verifier.encode()).digest()
        params = {
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "response_type": "code",
            "scope": "openid email",
            "state": attempt.state,
            "nonce": attempt.nonce,
            "code_challenge": base64.urlsafe_b64encode(digest).rstrip(b"=").decode(),
            "code_challenge_method": "S256",
            "prompt": "select_account",
        }
        return f"{_AUTHORIZE}?{urlencode(params)}"

    def identify(self, code: str, attempt: SignInAttempt) -> Identity:
        try:
            response = requests.post(
                _TOKEN,
                data={
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "redirect_uri": self.redirect_uri,
                    "grant_type": "authorization_code",
                    "code": code,
                    "code_verifier": attempt.code_verifier,
                },
                timeout=10,
            )
            response.raise_for_status()
            claims = id_token.verify_oauth2_token(  # type: ignore[no-untyped-call]
                response.json()["id_token"], Request(), self.client_id
            )
        except (requests.RequestException, GoogleAuthError, ValueError, KeyError) as error:
            raise _not_confirmed() from error
        if claims.get("nonce") != attempt.nonce or claims.get("email_verified") is not True:
            raise _not_confirmed()
        return Identity(subject=claims["sub"], email=claims["email"])
