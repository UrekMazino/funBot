"""OKX public API client — read-only, rate-limited, logged.

Hard rules (CONTEXT.md): public endpoints only, no auth, min 150ms between
calls, 429 -> sleep 5s retry once, 5xx -> sleep 2s retry twice, log every
call.

Pagination note (empirical, supersedes CONTEXT's `before` hint): for both
funding-rate-history and history-candles, OKX's `after` parameter returns
records OLDER than the supplied timestamp — proven against live responses
in the parent program's d3_funding_reality.py. We paginate to older data
with `after` = oldest timestamp seen so far.
"""

from __future__ import annotations

import time
from pathlib import Path

import certifi
import httpx

from config import OKX_BASE, RATE_LIMIT_SLEEP_S, RETRY_429_SLEEP_S, RETRY_5XX_SLEEP_S


class OkxPublicClient:
    def __init__(self, log_path: Path):
        self._client = httpx.Client(base_url=OKX_BASE, timeout=20.0, verify=certifi.where())
        self._log = log_path.open("a", encoding="utf-8")
        self._last_call = 0.0
        self.calls = 0

    def close(self) -> None:
        self._client.close()
        self._log.close()

    def _log_line(self, msg: str) -> None:
        self._log.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")
        self._log.flush()

    def get(self, path: str, params: dict | None = None) -> list:
        """GET a public endpoint, return the `data` array. Raises on failure."""
        wait = RATE_LIMIT_SLEEP_S - (time.monotonic() - self._last_call)
        if wait > 0:
            time.sleep(wait)

        attempts_5xx = 0
        while True:
            self._last_call = time.monotonic()
            self.calls += 1
            try:
                r = self._client.get(path, params=params or {})
            except httpx.HTTPError as e:
                self._log_line(f"ERR  {path} {params} -> {type(e).__name__}: {e}")
                raise
            if r.status_code == 429:
                self._log_line(f"429  {path} {params} -> sleeping {RETRY_429_SLEEP_S}s, retry once")
                time.sleep(RETRY_429_SLEEP_S)
                r = self._client.get(path, params=params or {})
                if r.status_code == 429:
                    raise RuntimeError(f"429 twice on {path}")
            if 500 <= r.status_code < 600:
                attempts_5xx += 1
                if attempts_5xx > 2:
                    raise RuntimeError(f"{r.status_code} three times on {path}")
                self._log_line(f"{r.status_code}  {path} -> sleeping {RETRY_5XX_SLEEP_S}s, retry {attempts_5xx}/2")
                time.sleep(RETRY_5XX_SLEEP_S)
                continue
            body = r.json()
            if body.get("code") != "0":
                self._log_line(f"API-ERR {path} {params} -> code={body.get('code')} msg={body.get('msg')}")
                raise RuntimeError(f"OKX error on {path}: {body.get('code')} {body.get('msg')}")
            data = body.get("data", [])
            self._log_line(f"OK   {path} {params} -> {len(data)} rows")
            return data

    # ---- typed helpers ----

    def instruments_swap(self) -> list:
        return self.get("/api/v5/public/instruments", {"instType": "SWAP"})

    def tickers_swap(self) -> list:
        return self.get("/api/v5/market/tickers", {"instType": "SWAP"})

    def funding_history_page(self, inst_id: str, after_ms: int | None) -> list:
        p = {"instId": inst_id, "limit": "100"}
        if after_ms:
            p["after"] = str(after_ms)
        return self.get("/api/v5/public/funding-rate-history", p)

    # NOTE (plan-vs-API delta, recorded): OKX has no 8H bar (51000 Parameter
    # bar error; valid bars jump 6H -> 12H). We fetch 4H (UTC-aligned,
    # verified live) and the collection step filters to bars opening at the
    # funding settlement hours (00/08/16 UTC) — one price row per settlement,
    # same downstream schema the plan specified.

    def candles_4h_page(self, inst_id: str, after_ms: int | None) -> list:
        p = {"instId": inst_id, "bar": "4H", "limit": "100"}
        if after_ms:
            p["after"] = str(after_ms)
        return self.get("/api/v5/market/history-candles", p)

    def index_candles_4h_page(self, index_id: str, after_ms: int | None) -> list:
        p = {"instId": index_id, "bar": "4H", "limit": "100"}
        if after_ms:
            p["after"] = str(after_ms)
        return self.get("/api/v5/market/history-index-candles", p)
