from urllib.parse import parse_qs, urlsplit

import pytest

from class_accounting.adapters import google
from class_accounting.adapters.google import GoogleIdentityProvider
from class_accounting.application.ports import SignInAttempt
from class_accounting.domain.errors import NotAllowed
from class_accounting.domain.people import Role
from class_accounting.entrypoints.json_data import typescript
from class_accounting.entrypoints.local_api import test_sign_in as local_sign_in
from class_accounting.entrypoints.manage import _TYPES_FILE, typescript_types

ATTEMPT = SignInAttempt(state="state", nonce="nonce", code_verifier="verifier")
PROVIDER = GoogleIdentityProvider(
    client_id="client", client_secret="secret", redirect_uri="http://localhost/callback"
)
CLAIMS = {"sub": "g-1", "email": "ada@example.com", "email_verified": True, "nonce": "nonce"}


class TokenResponse:
    def raise_for_status(self):
        pass

    def json(self):
        return {"id_token": "signed"}


def answer_with(monkeypatch, claims):
    sent = {}
    monkeypatch.setattr(
        google.requests, "post", lambda url, data, timeout: sent.update(data) or TokenResponse()
    )
    monkeypatch.setattr(google.id_token, "verify_oauth2_token", lambda *_: claims)
    return sent


def test_google_sign_in(monkeypatch):
    query = parse_qs(urlsplit(PROVIDER.authorization_url(ATTEMPT)).query)
    assert query["state"] == ["state"] and query["scope"] == ["openid email"]
    assert "verifier" not in str(query)

    sent = answer_with(monkeypatch, CLAIMS)
    identity = PROVIDER.identify("code", ATTEMPT)
    assert (identity.subject, identity.email) == ("g-1", "ada@example.com")
    assert sent["code_verifier"] == "verifier"


@pytest.mark.parametrize("change", [{"nonce": "other"}, {"email_verified": False}])
def test_google_answer_that_does_not_fit_is_refused(monkeypatch, change):
    answer_with(monkeypatch, CLAIMS | change)
    with pytest.raises(NotAllowed):
        PROVIDER.identify("code", ATTEMPT)


def test_local_test_sign_in(database, register):
    ada = register("<Ada>", "ada@example.com", Role.ACCOUNTANT)
    tom = register("Tom", None, Role.STUDENT)
    page = local_sign_in(database, "http://localhost:5173", None)["body"]
    assert "&lt;Ada&gt;" in page and "Tom" in page
    signed_in = local_sign_in(database, "http://localhost:5173", str(ada.id))
    assert signed_in["cookies"][0].startswith("session=")
    refused = local_sign_in(database, "http://localhost:5173", str(tom.id))
    assert refused["cookies"] == [] and "no_access" in refused["headers"]["Location"]


def test_typescript_types_are_up_to_date():
    assert typescript(Role).endswith("'accountant' | 'teacher' | 'student'\n")
    assert _TYPES_FILE.read_text("utf-8") == typescript_types(), "Run `npm run types`."
