"""Fetch a public web page for a workflow draft. Everything fetched is data.

http(s) only, public addresses only, checked again on every redirect. The address
we checked is the address we connect to, so a name cannot resolve to something
private between the check and the request.
"""

from __future__ import annotations

import ipaddress
import re
import socket
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

import httpx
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
            try:
                parts = urlsplit(url)
            except ValueError as exc:
                raise NotebookError("that is not a valid address.") from exc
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
                    try:
                        url = urljoin(url, response.headers.get("location", ""))
                    except ValueError as exc:
                        raise NotebookError("the page redirects to a bad address.") from exc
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


SKIP = {"script", "style", "noscript", "nav", "footer", "header", "aside", "form", "svg", "template"}
VOID = {"br", "img", "hr", "meta", "link", "input", "source", "wbr", "area", "base", "col", "embed", "track"}


REFERENCES = re.compile(r"reference|footnote|citation|bibliograph|\btoc\b|breadcrumb|pagination", re.I)


def _tidy(parts: list[str]) -> str:
    return re.sub(r"\s+([.,;:!?)\]’])", r"\1", " ".join("".join(parts).split()))


class _Page(HTMLParser):
    """Pull out the title, first paragraph, ordered lists and headings in one pass.

    One pass matters: a general parser goes quadratic on badly nested tags, and this page came from anywhere."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta: dict[str, str] = {}
        self.blocks: list[tuple[str, str, bool]] = []  # tag, text, inside article or main
        self.lists: list[tuple[list[str], bool]] = []
        self.skip = self.main = 0
        self.open: list[list] = []  # [tag, text parts]
        self.ol: list[dict] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta" and (a.get("name") or a.get("property")) in ("citation_title", "og:title"):
            self.meta.setdefault(a.get("name") or a.get("property"), a.get("content") or "")
        self._space()
        if tag in VOID:
            return
        if tag in SKIP:
            self.skip += 1
        if self.skip:
            return
        if tag in ("article", "main"):
            self.main += 1
        if tag == "ol":
            self._close_list_item()
            listing = REFERENCES.search((a.get("class") or "") + " " + (a.get("id") or ""))
            self.ol.append({"items": None if listing else [], "text": None, "in": bool(self.main)})
        elif tag == "ul" and self.ol:
            self.ol.append({"items": None, "text": None, "in": False})  # a nested bullet list is not a step
        elif tag == "li" and self.ol:
            self._close_list_item()
            self.ol[-1]["text"] = []
        elif tag in ("title", "h1", "h2", "h3", "p"):
            self._close_block()
            self.open = [[tag, []]]

    def handle_endtag(self, tag):
        self._space()
        if tag in SKIP:
            self.skip = max(0, self.skip - 1)
            return
        if self.skip:
            return
        if tag in ("article", "main"):
            self.main = max(0, self.main - 1)
        if tag in ("ol", "ul") and self.ol:
            self._close_list_item()
            done = self.ol.pop()
            if done["items"]:
                self.lists.append((done["items"], done["in"]))
        elif tag == "li" and self.ol:
            self._close_list_item()
        elif self.open and tag == self.open[0][0]:
            self._close_block()

    def _space(self):
        """Tags separate words: <span>01</span><span>Why</span> is not 'Why01'."""
        if self.open:
            self.open[0][1].append(" ")
        if self.ol and self.ol[-1]["text"] is not None:
            self.ol[-1]["text"].append(" ")

    def _close_list_item(self):
        if self.ol and self.ol[-1]["text"] is not None:
            text = _tidy(self.ol[-1]["text"])
            if self.ol[-1]["items"] is not None and text:
                self.ol[-1]["items"].append(text)
            self.ol[-1]["text"] = None

    def _close_block(self):
        if self.open:
            tag, parts = self.open[0]
            text = _tidy(parts)
            if text:
                self.blocks.append((tag, text, bool(self.main)))
            self.open = []

    def handle_data(self, data):
        if self.skip:
            return
        if self.open:
            self.open[0][1].append(data)
        for level in self.ol[-1:]:
            if level["text"] is not None:
                level["text"].append(data)


def _clip(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 3].rsplit(" ", 1)[0] + "..."


def draft_card(url: str, html: str) -> dict:
    """Draft a card from the page's structure: its longest ordered list, else its section headings.

    The draft is a starting point for the user to edit. It does not claim to understand the page."""
    page = _Page()
    page.feed(html)
    page.close()
    page._close_block()
    has_main = any(m for *_, m in page.blocks)
    blocks = [(t, x) for t, x, m in page.blocks if m or not has_main]
    title = page.meta.get("citation_title") or page.meta.get("og:title") or \
        next((x for t, x, _ in page.blocks if t == "h1"), "")
    if not title:
        title = re.split(r"\s[|\\]\s", next((x for t, x, _ in page.blocks if t == "title"), ""))[0]
    title = _clip(" ".join(title.split()) or urlsplit(url).hostname or "Untitled page", 110)
    intro = next((x for t, x in blocks if t == "p" and len(x) > 60), "")
    lists = [[i for i in items if len(i) >= 8] for items, m in page.lists if m or not has_main]
    best = max(lists, key=len, default=[])
    how = "ordered list"
    if len(best) < 3:
        heads = [x for t, x in blocks if t in ("h2", "h3")]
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
