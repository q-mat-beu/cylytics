"""One-time interactive Garmin Connect login: python -m app.garmin.login

Prompts for credentials (and an MFA code if your account requires it) and saves
OAuth tokens to TOKENSTORE. The server and sync reuse those tokens without ever
seeing your password; they refresh automatically and typically last for months.
"""

from __future__ import annotations

import getpass

from app.garmin.client import TOKENSTORE


def main() -> None:
    from garminconnect import Garmin

    email = input("Garmin Connect email: ").strip()
    password = getpass.getpass("Garmin Connect password: ")

    client = Garmin(email=email, password=password, return_on_mfa=True)
    result1, result2 = client.login()
    if result1 == "needs_mfa":
        mfa_code = input("MFA code: ").strip()
        client.resume_login(result2, mfa_code)

    # Persist tokens (written as TOKENSTORE/garmin_tokens.json) so the server
    # can resume without credentials.
    TOKENSTORE.mkdir(parents=True, exist_ok=True)
    client.client.dump(str(TOKENSTORE))
    print(f"Logged in. Tokens saved to {TOKENSTORE} — you can now run the server and sync.")


if __name__ == "__main__":
    main()
