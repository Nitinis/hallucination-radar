"""Optional package-existence check against PyPI and npm. Off by default.

Only existence of a package or version is read (HTTP status). The client has no auth header and
may only build URLs for the two hosts below. Docs: https://docs.pypi.org/api/json/ and
https://github.com/npm/registry/blob/main/docs/REGISTRY-API.md
shortcut: no cache and no rate-limit handling; both registries' limits are unverified. Add a cache if used a lot.
"""
import re
from urllib.parse import quote

import httpx2

from . import errors as E

ALLOWED_HOSTS = ("pypi.org", "registry.npmjs.org")
PYPI_RE = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9._-]{0,98}[A-Za-z0-9])?$")
NPM_RE = re.compile(r"^(@[a-z0-9~-][a-z0-9._~-]{0,99}/)?[a-z0-9~-][a-z0-9._~-]{0,99}$")
VERSION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+!-]{0,63}$")


def make_client(timeout: float, transport=None) -> httpx2.AsyncClient:
    """No default headers, so no Authorization can ever be attached. No redirects."""
    return httpx2.AsyncClient(timeout=timeout, follow_redirects=False, transport=transport)


def build_urls(ecosystem: str, library: str, version: str | None) -> tuple[str, str | None]:
    if version is not None and not VERSION_RE.match(version):
        raise E.fail(E.BAD_REGISTRY)
    if ecosystem == "pypi":
        if not PYPI_RE.match(library):
            raise E.fail(E.BAD_REGISTRY)
        name = re.sub(r"[-_.]+", "-", library).lower()
        pkg = f"https://pypi.org/pypi/{quote(name, safe='')}/json"
        ver = f"https://pypi.org/pypi/{quote(name, safe='')}/{quote(version, safe='')}/json" if version else None
    elif ecosystem == "npm":
        if not NPM_RE.match(library):
            raise E.fail(E.BAD_REGISTRY)
        enc = quote(library, safe="@").replace("/", "%2f")
        pkg = f"https://registry.npmjs.org/{enc}"
        ver = f"https://registry.npmjs.org/{enc}/{quote(version, safe='')}" if version else None
    else:
        raise E.fail(E.BAD_REGISTRY)
    for u in (pkg, ver):
        if u and httpx2.URL(u).host not in ALLOWED_HOSTS:
            raise E.fail(E.BAD_REGISTRY)
    return pkg, ver


async def _status(client: httpx2.AsyncClient, url: str) -> int | None:
    try:
        async with client.stream("GET", url) as r:  # status only, the body is never read
            return r.status_code
    except httpx2.HTTPError:
        return None


async def check(client: httpx2.AsyncClient, ecosystem: str, library: str, version: str | None) -> dict:
    pkg_url, ver_url = build_urls(ecosystem, library, version)
    out = {"checked": True, "ecosystem": ecosystem, "package_exists": None, "version_exists": None,
           "url": pkg_url, "note": ""}
    s = await _status(client, pkg_url)
    if s == 200:
        out["package_exists"] = True
    elif s == 404:
        out["package_exists"] = False
        out["note"] = "Not found in the public registry. It may be private, local or a git install."
        return out
    else:
        out["note"] = "Registry unavailable or unexpected answer. No effect on the status."
        return out
    if ver_url:
        out["url"] = ver_url
        s = await _status(client, ver_url)
        if s == 200:
            out["version_exists"] = True
        elif s == 404:
            out["version_exists"] = False
            out["note"] = "Version not found. It may be a pre-release, yanked or private."
        else:
            out["note"] = "Version lookup unavailable. No effect on the status."
    return out


def is_missing(result: dict) -> bool:
    return result.get("package_exists") is False or result.get("version_exists") is False
