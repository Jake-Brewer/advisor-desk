#!/usr/bin/env python3
"""Sign in to Salesforce once (OAuth 2.0 web flow with PKCE; no password or client secret here).

    python3 connect/salesforce_login.py CONSUMER_KEY [--login-url https://YOURDOMAIN.my.salesforce.com]

Opens your browser, you sign in, and the refresh token is saved outside the repo (mode 600).
"""
import argparse
import base64
import hashlib
import json
import os
import secrets
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

import httpx

REDIRECT = "http://localhost:1717/callback"


def pkce() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    return verifier, challenge


def wait_for_code(state: str) -> str:
    got = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
            if q.get("state") == state:  # ignore anything we did not start
                got.update(q)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"Done. You can close this tab.")

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 1717), Handler)
    while not got:
        server.handle_request()
    server.server_close()
    if "code" not in got:
        raise SystemExit(f"Salesforce said: {got.get('error_description', got.get('error'))}")
    return got["code"]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("consumer_key")
    ap.add_argument("--login-url", default="https://login.salesforce.com")
    a = ap.parse_args()
    verifier, challenge = pkce()
    state = secrets.token_urlsafe(16)
    url = f"{a.login_url}/services/oauth2/authorize?" + urlencode({
        "response_type": "code", "client_id": a.consumer_key, "redirect_uri": REDIRECT,
        "scope": "api refresh_token", "state": state,
        "code_challenge": challenge, "code_challenge_method": "S256"})
    print("Opening:", url)
    webbrowser.open(url)
    r = httpx.post(f"{a.login_url}/services/oauth2/token", timeout=30, data={
        "grant_type": "authorization_code", "code": wait_for_code(state), "client_id": a.consumer_key,
        "redirect_uri": REDIRECT, "code_verifier": verifier})
    r.raise_for_status()
    path = Path.home() / ".config" / "advisor-desk" / "salesforce.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump({"login_url": a.login_url, "client_id": a.consumer_key,
                   "refresh_token": r.json()["refresh_token"]}, f)
    print("Connected. Next: python3 connect/salesforce_seed.py")


if __name__ == "__main__":
    main()
