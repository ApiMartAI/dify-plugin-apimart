"""No prompt or generation is needed to validate a configuration."""
import json
from pathlib import Path

import requests
from dify_plugin.errors.model import CredentialsValidateFailedError as Invalid

CATALOG = {m["id"]: m for m in json.loads(Path(__file__).with_name("catalog.json").read_text())}
LIST_URL = "https://api.apimart.ai/v1/models?expand=category&category=chat"
BASE = "https://api.apimart.ai/api/v1"


def api_key(credentials):
    key = credentials.get("api_key")
    if not isinstance(key, str) or not key or not key.isascii() or not key.isprintable() or " " in key:
        raise Invalid("Enter a valid APIMart key.")
    return key


def check_access(credentials, model=None):
    if model is not None and model not in CATALOG:
        raise Invalid("Use a supported model ID from the plugin README.")
    key = api_key(credentials)
    try:
        with requests.get(LIST_URL, headers={"Authorization": "Bearer " + key},
                          timeout=(4, 12), allow_redirects=False) as response:
            if response.status_code != 200:
                raise Invalid(f"APIMart catalog returned HTTP {response.status_code}. Check key access.")
            payload = response.json()
    except (requests.RequestException, ValueError):
        raise Invalid("Could not read the APIMart catalog. Check the connection and retry.") from None
    if (not isinstance(payload, dict) or payload.get("success") is False
            or not isinstance(payload.get("data"), list)):
        raise Invalid("Unexpected APIMart catalog format.")
    ids = {row["id"] for row in payload["data"] if isinstance(row, dict)
           and row.get("category") == "chat" and isinstance(row.get("id"), str)
           and row["id"] in CATALOG}
    if (model is not None and model not in ids) or not ids:
        raise Invalid("The key does not grant access to the selected chat model. Check the key's model group.")
