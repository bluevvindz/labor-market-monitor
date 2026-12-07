"""Offline HTTP double serving tests/fixtures payloads, so CI runs the whole pipeline without network."""
from __future__ import annotations

import json

from lmm.core import REPO_ROOT, SourceError

FIX = REPO_ROOT / "tests" / "fixtures"


class FakeResponse:
    def __init__(self, body: bytes | str, status: int = 200):
        self.content = body if isinstance(body, bytes) else body.encode()
        self.text = self.content.decode("utf-8", "replace")
        self.status_code = status

    def json(self):
        return json.loads(self.text)


class FixtureHttp:
    offline = True

    def __init__(self):
        self.calls: list[str] = []

    def _route(self, url: str, body: dict | None = None) -> FakeResponse:
        if "api.bls.gov" in url:
            data = json.loads((FIX / "bls.json").read_text())
            wanted = set((body or {}).get("seriesid", []))
            data["Results"]["series"] = [s for s in data["Results"]["series"] if s["seriesID"] in wanted] + [
                {"seriesID": sid, "data": []} for sid in sorted(wanted - {s["seriesID"] for s in data["Results"]["series"]})]
            return FakeResponse(json.dumps(data))
        if "bls.gov/oes/special-requests/" in url:
            f = FIX / "oews" / url.rsplit("/", 1)[1]
            return FakeResponse(f.read_bytes()) if f.exists() else FakeResponse(b"not found", 404)
        if "raw.githubusercontent.com/hiring-lab/" in url:
            return FakeResponse((FIX / "indeed" / url.rsplit("/", 1)[1]).read_bytes())
        raise SourceError(f"no fixture for {url}")

    def get(self, url: str, **kw) -> FakeResponse:
        self.calls.append(url)
        return self._route(url)

    def post(self, url: str, json: dict | None = None, **kw) -> FakeResponse:
        self.calls.append(url)
        return self._route(url, json)
