import json
from pathlib import Path

import httpx

# ---- Config ----
API_KEY = "e4318e6687b0e8d832472e149f8b1db7b1ef57317991e626cf360f1b93912ee5"
TEAM_ID = "icollect"
REQUEST_URL = "https://api.scrydex.com/en/cards"  # full URL of the endpoint to test
OUTPUT_FILE = Path("scripts/testings/response.json")

# Header names are assumptions; check the API docs for the exact names.
API_KEY_HEADER = "X-Api-Key"
TEAM_ID_HEADER = "X-Team-ID"


def main() -> None:
    headers = {
        API_KEY_HEADER: API_KEY,
        TEAM_ID_HEADER: TEAM_ID,
    }

    response = httpx.get(REQUEST_URL, headers=headers, timeout=30.0)

    try:
        body = response.json()
    except ValueError:
        body = response.text  # not JSON, save the raw text

    result = {
        "request": {"method": "GET", "url": REQUEST_URL},
        "status_code": response.status_code,
        "response_headers": dict(response.headers),
        "body": body,
    }

    OUTPUT_FILE.write_text(
        json.dumps(result, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"{response.status_code} -> {OUTPUT_FILE.resolve()}")


if __name__ == "__main__":
    main()