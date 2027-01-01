"""AWS Lambda starts here. Only real Google sign-in exists in this entry point."""

import os
from typing import Any

from aws_lambda_powertools.utilities.typing import LambdaContext

from class_accounting.adapters.db.database import Database
from class_accounting.adapters.google import GoogleIdentityProvider
from class_accounting.entrypoints.api import create_api

_app_url = os.environ["APP_URL"]

# Created once per Lambda instance, so requests reuse the database connection.
_api = create_api(
    Database(os.environ["DATABASE_URL"]),
    GoogleIdentityProvider(
        client_id=os.environ["GOOGLE_CLIENT_ID"],
        client_secret=os.environ["GOOGLE_CLIENT_SECRET"],
        redirect_uri=f"{_app_url}/api/auth/callback",
    ),
    _app_url,
)


def handler(event: dict[str, Any], context: LambdaContext) -> dict[str, Any]:
    return _api.resolve(event, context)
