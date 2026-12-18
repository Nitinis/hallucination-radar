"""Backend HTTP client. Fixed base URL, key added per request, no redirects."""
import asyncio
import re
from typing import Any

import httpx2

from . import errors as E
from .config import Config

_CODE = re.compile(r"^[a-z_]{1,40}$")


def _error_code(resp: httpx2.Response) -> tuple[str, list[str]]:
    try:
        err = resp.json()["error"]
        code = err.get("code", "")
        fields = [".".join(str(p) for p in d.get("loc", [])[1:])[:60] for d in (err.get("details") or [])[:5]]
    except Exception:
        return "", []
    return (code if isinstance(code, str) and _CODE.match(code) else ""), [f for f in fields if f]


def map_error(resp: httpx2.Response):
    """Turn an error response into a ToolError with a fixed message."""
    s = resp.status_code
    code, fields = _error_code(resp)
    if s == 401:
        return E.fail(E.UNAUTH)
    if s == 403:
        if code.startswith("consent_"):
            return E.fail(f"Consent failed ({code}). Run preview_report again and ask the user again.")
        return E.fail(E.NOT_ALLOWED)
    if s == 404:
        return E.fail(E.NOT_FOUND)
    if s == 409:
        return E.fail(E.CONFLICT)
    if s == 413:
        return E.fail(E.TOO_LARGE)
    if s == 422:
        extra = f" fields: {', '.join(fields)}" if fields else ""
        return E.fail(f"The backend refused the input ({code or 'validation_error'}).{extra}")
    if s == 429:
        try:
            n = max(1, min(int(resp.headers.get("retry-after", "30")), 3600))
        except ValueError:
            n = 30
        return E.fail(f"Rate limited. Retry in {n} seconds.")
    if s == 503:
        return E.fail(E.BUSY)
    return E.fail(E.BACKEND)


class BackendClient:
    def __init__(self, cfg: Config, transport=None, retry_sleep: float | None = None):
        self._key = cfg.api_key
        self._retry_sleep = retry_sleep
        self._http = httpx2.AsyncClient(base_url=cfg.api_url, timeout=cfg.timeout, follow_redirects=False,
                                        transport=transport, headers={"Accept": "application/json"})

    async def aclose(self) -> None:
        await self._http.aclose()

    async def request(self, method: str, path: str, *, params: dict | None = None, json: Any = None) -> Any:
        if not self._key:
            raise E.fail(E.NO_KEY)
        headers = {"Authorization": f"Bearer {self._key}"}
        resp = None
        for attempt in (0, 1):
            try:
                resp = await self._http.request(method, path, params=params, json=json, headers=headers)
            except httpx2.HTTPError:
                raise E.fail(E.DOWN) from None
            if resp.status_code == 503 and attempt == 0 and method == "GET":  # never repeat a POST: tokens are single use
                try:
                    wait = min(float(resp.headers.get("retry-after", "1")), 2.0)
                except ValueError:
                    wait = 1.0
                await asyncio.sleep(wait if self._retry_sleep is None else self._retry_sleep)
                continue
            break
        if 300 <= resp.status_code < 400:
            raise E.fail(E.DOWN)
        if resp.status_code >= 400:
            raise map_error(resp)
        try:
            return resp.json()
        except ValueError:
            raise E.fail(E.BACKEND) from None
