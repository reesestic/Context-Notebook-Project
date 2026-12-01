"""Fetch a public web page for a workflow draft. Everything fetched is data.

http(s) only, public addresses only, checked again on every redirect. The address
we checked is the address we connect to, so a name cannot resolve to something
private between the check and the request.
"""

from __future__ import annotations

import ipaddress
import re
import socket
from urllib.parse import urljoin, urlsplit

import httpx
from bs4 import BeautifulSoup

from .store import NotebookError

MAX_BYTES = 3_000_000
MAX_REDIRECTS = 5
TIMEOUT = 15.0


def resolve_public(host: str, port: int) -> str:
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (socket.gaierror, UnicodeError) as exc:
        raise NotebookError(f"cannot find the site '{host}'.") from exc
    addresses = [info[4][0].split("%")[0] for info in infos]
    for address in addresses:
        ip = ipaddress.ip_address(address)
        if getattr(ip, "ipv4_mapped", None):
            ip = ip.ipv4_mapped
        if not ip.is_global or ip.is_multicast:
            raise NotebookError(f"'{host}' is a private or local address. Only public pages can be imported.")
    return addresses[0]


def fetch(url: str, *, client: httpx.Client | None = None) -> tuple[str, str]:
    """Return (final_url, html)."""
    own = client is None
    client = client or httpx.Client(timeout=TIMEOUT, trust_env=False)
    try:
        for _ in range(MAX_REDIRECTS + 1):
            parts = urlsplit(url)
            if parts.scheme not in ("http", "https") or not parts.hostname:
                raise NotebookError("only http and https pages can be imported.")
            if parts.username or parts.password:
                raise NotebookError("the URL must not contain a user name or password.")
            try:
                port = parts.port or (443 if parts.scheme == "https" else 80)
            except ValueError as exc:
                raise NotebookError("the URL has a bad port.") from exc
            if port not in (80, 443):
                raise NotebookError("only the standard web ports 80 and 443 are allowed.")
            address = resolve_public(parts.hostname, port)
            literal = f"[{address}]" if ":" in address else address
            pinned = parts._replace(netloc=f"{literal}:{port}").geturl()
            request = client.build_request(
                "GET", pinned,
                headers={"Host": parts.hostname, "User-Agent": "Mozilla/5.0 (compatible; notebook-import)",
                         "Accept": "text/html,application/xhtml+xml"},
                extensions={"sni_hostname": parts.hostname})
            try:
                response = client.send(request, stream=True, follow_redirects=False)
            except httpx.HTTPError as exc:
                raise NotebookError(f"could not load the page: {type(exc).__name__}.") from exc
            try:
                if response.is_redirect:
                    url = urljoin(url, response.headers.get("location", ""))
                    continue
                if response.status_code != 200:
                    raise NotebookError(f"the page answered with status {response.status_code}.")
                kind = response.headers.get("content-type", "")
                if "html" not in kind:
                    raise NotebookError(f"the page is '{kind or 'unknown type'}', not HTML.")
                body = bytearray()
                try:
                    for chunk in response.iter_bytes():
                        body += chunk
                        if len(body) > MAX_BYTES:
                            raise NotebookError("the page is larger than 3 MB.")
                except httpx.HTTPError as exc:
                    raise NotebookError(f"the page stopped loading: {type(exc).__name__}.") from exc
                return url, body.decode(response.charset_encoding or "utf-8", errors="replace")
            finally:
                response.close()
        raise NotebookError("too many redirects.")
    finally:
        if own:
            client.close()


def _text(node) -> str:
    return re.sub(r"\s+", " ", node.get_text(" ", strip=True)).strip()


def _clip(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 3].rsplit(" ", 1)[0] + "..."


def draft_card(url: str, html: str) -> dict:
    """Draft a card from the page's structure: its longest ordered list, else its section headings.

    The draft is a starting point for the user to edit. It does not claim to understand the page."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "nav", "footer", "header", "aside", "form", "svg", "template"]):
        tag.decompose()
    meta = soup.find("meta", attrs={"name": "citation_title"}) or soup.find("meta", attrs={"property": "og:title"})
    h1 = soup.find("h1")
    title = (meta.get("content") or "").strip() if meta else ""
    title = title or (_text(h1) if h1 else "")
    if not title and soup.title:
        title = re.split(r"\s[|\\]\s", _text(soup.title))[0]
    title = _clip(title or urlsplit(url).hostname or "Untitled page", 110)
    body = soup.find("article") or soup.find("main") or soup.body or soup
    intro = next((_text(p) for p in body.find_all("p") if len(_text(p)) > 60), "")

    lists = [[_text(li) for li in ol.find_all("li", recursive=False)] for ol in body.find_all("ol")]
    lists = [[t for t in items if 8 <= len(t)] for items in lists]
    best = max(lists, key=len, default=[])
    how = "ordered list"
    if len(best) < 3:
        heads = [_text(h) for h in body.find_all(["h2", "h3"])]
        skip = re.compile(r"^(references|acknowledge?ments?|conclusion|related|further reading|footnotes|"
                          r"share|subscribe|comments|abstract|table of contents|contents|appendix|submission history|"
                          r"access paper|additional features|current browse|bibtex|bookmark|\d+ blog links?|"
                          r"authors|get started|what comes next)", re.I)
        heads = [re.sub(r"^\d{1,2}[.)]?\s+", "", h) for h in heads]
        heads = list(dict.fromkeys(h for h in heads if 4 <= len(h) <= 140 and not skip.match(h)))
        best, how = heads, "section headings"
    if len(best) < 2:
        raise NotebookError("no list or headings on this page look like steps. Add the workflow by hand instead.")
    return {
        "name": title,
        "purpose": _clip(intro, 280) or f"Draft from {urlsplit(url).hostname}.",
        "when_to_use": "Draft. Say when you would use this before approving it.",
        "steps": [{"do": _clip(s, 380), "done_when": ""} for s in best[:15]],
        "source_type": "research",
        "citation_title": title,
        "citation_url": url,
        "tags": ["from-url"],
        "drafted_from": how,
    }
