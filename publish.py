"""Write the public copy of the dashboard to site/: the page plus one file of saved replies.
Needs the local server running. No key is written: only the server's replies are saved.

Run:  python3 publish.py
"""
import json
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "site"
PEOPLE = [("POL-100101", "1980-05-22"), ("POL-100102", "1987-09-03"), ("POL-100105", "1969-03-03"), ("POL-999999", "1990-01-01")]
CLAIMS = ["CLM-5001", "CLM-5002", "CLM-5003", "CLM-9999"]


def get(path, **params):
    url = f"http://localhost:8790/api/{path}?{urllib.parse.urlencode(params)}"
    with urllib.request.urlopen(urllib.request.Request(url, headers={"x-dashboard": "1"}), timeout=60) as r:
        return json.load(r)


status = get("status")
data = {
    "status": {"agent_id": "saved", "agent_name": status["agent_name"], "as_of": datetime.now(timezone.utc).isoformat()},
    "calls": get("calls"), "tests": get("tests"),
    "policies": {f"{p} {d}": get("policy", policy_number=p, dob=d) for p, d in PEOPLE},
    "claims": {c: get("claim", claim_id=c) for c in CLAIMS},
}
page = (ROOT / "dashboard/index.html").read_text()
page = page.replace('<html lang="en">', '<html lang="en" data-mode="public">', 1)
page = re.sub(r'<script src="https://cdn\.jsdelivr\.net/gh/bolna-ai/[^>]*></script>\n', "", page)
text = json.dumps(data, ensure_ascii=False, indent=1)

secrets = [line.split("=", 1)[1].strip() for line in (ROOT / "dashboard/.env").read_text().splitlines() if "_KEY=" in line]
if any(s and s in text + page for s in secrets):
    raise SystemExit("Stopped: a key would have been published.")
SITE.mkdir(exist_ok=True)
(SITE / "index.html").write_text(page)
(SITE / "data.json").write_text(text)
print(f"Saved {len(data['calls']['calls'])} calls to {SITE}")
