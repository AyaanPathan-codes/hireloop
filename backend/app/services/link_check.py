"""Check that profile links open. Runs in the worker, never in a request.

The server fetches user-supplied URLs, so every hop (including redirects) must resolve
to a public IP address. Otherwise a user could make us probe internal services (SSRF).
"""
import ipaddress
import socket
from urllib.parse import urljoin, urlsplit

import httpx

TIMEOUT = httpx.Timeout(6.0, connect=4.0)
MAX_REDIRECTS = 4
MAX_LINKS = 25
HEADERS = {"User-Agent": "GetTailrdLinkCheck/1.0"}

# Sites that block bots but whose links are fine if well-formed (we can't verify them by fetching).
BOT_BLOCKING_HOSTS = ("linkedin.com",)


class BlockedAddress(Exception):
    pass


def _resolves_to_public_ip(host: str) -> bool:
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror:
        return False
    return all(ipaddress.ip_address(info[4][0]).is_global for info in infos)


def _check_host(url: str, resolver) -> None:
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise BlockedAddress("only public http(s) links can be checked")
    if not resolver(parts.hostname):
        raise BlockedAddress("address is not public or does not exist")


def check_one(url: str, client: httpx.Client, resolver=_resolves_to_public_ip) -> dict:
    """Return {url, ok, status, note}. Never raises."""
    if url.lower().startswith("mailto:"):
        return {"url": url, "ok": True, "status": None, "note": "email link"}
    host = (urlsplit(url).hostname or "").lower()
    if any(host == h or host.endswith("." + h) for h in BOT_BLOCKING_HOSTS):
        return {"url": url, "ok": True, "status": None, "note": "can't be checked automatically"}

    current = url
    try:
        for _ in range(MAX_REDIRECTS + 1):
            _check_host(current, resolver)
            res = client.head(current)
            if res.status_code in (403, 405, 501):  # some servers reject HEAD
                res = client.get(current)
            if res.is_redirect and "location" in res.headers:
                current = urljoin(current, res.headers["location"])
                continue
            ok = res.status_code < 400
            return {"url": url, "ok": ok, "status": res.status_code,
                    "note": None if ok else f"returned {res.status_code}"}
        return {"url": url, "ok": False, "status": None, "note": "too many redirects"}
    except BlockedAddress as e:
        return {"url": url, "ok": False, "status": None, "note": str(e)}
    except httpx.TimeoutException:
        return {"url": url, "ok": False, "status": None, "note": "timed out"}
    except httpx.HTTPError:
        return {"url": url, "ok": False, "status": None, "note": "could not connect"}


def check_links(urls: list[str], transport: httpx.BaseTransport | None = None,
                resolver=_resolves_to_public_ip) -> list[dict]:
    unique = list(dict.fromkeys(urls))[:MAX_LINKS]
    with httpx.Client(timeout=TIMEOUT, headers=HEADERS, follow_redirects=False,
                      transport=transport) as client:
        return [check_one(u, client, resolver) for u in unique]
