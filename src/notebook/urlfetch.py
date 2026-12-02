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
BLOCKS = ("title", "h1", "h2", "h3", "p")
KEPT = SKIP | {"article", "main", "ol", "ul", "li", "div", "section", "body", "html", "head", "table", "td", *BLOCKS}
VOID = {"br", "img", "hr", "meta", "link", "input", "source", "wbr", "area", "base", "col", "embed", "track"}


REFERENCES = re.compile(r"reference|footnote|citation|bibliograph|\btoc\b|breadcrumb|pagination", re.I)


def _tidy(parts: list[str]) -> str:
    return re.sub(r"\s+([.,;:!?)\]’])", r"\1", " ".join("".join(parts).split()))


class _Page(HTMLParser):
    """Pull out the title, first paragraph, ordered lists and headings in one pass.

    One pass matters: a general parser goes quadratic on badly nested tags, and this page came
    from anywhere. Open tags are kept on a stack, so a forgotten end tag is closed by its parent."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta: dict[str, str] = {}
        self.blocks: list[tuple[str, str, str]] = []  # tag, text, region
        self.lists: list[tuple[list[str], str]] = []
        self.stack: list[str] = []
        self.count: dict[str, int] = {}
        self.skipping = 0
        self.articles = 0
        self.block: list | None = None  # [tag, text parts, region]
        self.ol: list[dict] = []

    # -- where we are --

    def _region(self) -> str:
        if self.count.get("article"):
            return f"article {self.articles}"
        return "main" if self.count.get("main") else "body"

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self._text(" ")
        if tag == "meta" and (a.get("name") or a.get("property")) in ("citation_title", "og:title"):
            self.meta.setdefault(a.get("name") or a.get("property"), a.get("content") or "")
        if tag in VOID:
            return
        if self.skipping and (tag == "main" or (tag == "article" and not self.articles)):
            while self.skipping:  # the menu before the content was never closed
                self._pop()
        if tag not in KEPT:
            return
        if tag in SKIP:
            self._close_block()
            self.skipping += 1
        elif not self.skipping:
            if tag == "article" and not self.count.get("article"):
                self.articles += 1
            if tag in ("ol", "ul"):
                self._close_block()
                # a bullet list inside a step is not a list of steps
                steps = tag == "ol" and not REFERENCES.search(f"{a.get('class') or ''} {a.get('id') or ''}")
                self.ol.append({"items": [] if steps else None, "text": None, "region": self._region()})
            elif tag == "li" and self.ol:
                self._end_item()
                self.ol[-1]["text"] = []
            elif tag in BLOCKS:
                self._close_block()
                self.block = [tag, [], self._region()]
        if tag not in ("li", *BLOCKS):  # these may be left open in valid HTML, so they are not tracked
            self.stack.append(tag)
            self.count[tag] = self.count.get(tag, 0) + 1

    def handle_startendtag(self, tag, attrs):
        if tag == "meta":
            self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        self._text(" ")
        if tag in BLOCKS:
            if self.block and self.block[0] == tag:
                self._close_block()
        elif tag == "li":
            self._end_item()
        elif self.count.get(tag):
            while self._pop() != tag:
                pass

    def _pop(self) -> str:
        tag = self.stack.pop()
        self.count[tag] -= 1
        if tag in SKIP:
            self.skipping -= 1
        elif not self.skipping and tag in ("ol", "ul") and self.ol:
            self._end_item()
            done = self.ol.pop()
            if done["items"]:
                self.lists.append((done["items"], done["region"]))
        return tag

    def finish(self) -> None:
        self.close()
        self._close_block()
        while self.stack:
            self._pop()

    # -- text --

    def _text(self, data: str) -> None:
        if self.block:
            self.block[1].append(data)
        if self.ol and self.ol[-1]["text"] is not None:
            self.ol[-1]["text"].append(data)

    def handle_data(self, data):
        if not self.skipping:
            self._text(data)

    def _end_item(self) -> None:
        if self.ol and self.ol[-1]["text"] is not None:
            text = _tidy(self.ol[-1]["text"])
            if self.ol[-1]["items"] is not None and text:
                self.ol[-1]["items"].append(text)
            self.ol[-1]["text"] = None

    def _close_block(self) -> None:
        if self.block:
            text = _tidy(self.block[1])
            if text:
                self.blocks.append((self.block[0], text, self.block[2]))
            self.block = None


def _pick_region(page: _Page) -> set[str]:
    """The first article with something in it, else the main part, else the whole page.
    Later articles are usually links to other posts."""
    regions = {r for *_, r in page.blocks} | {r for _, r in page.lists}
    for n in range(1, page.articles + 1):
        name = f"article {n}"
        size = sum(len(items) for items, r in page.lists if r == name) + sum(t in ("h2", "h3") for t, _, r in page.blocks if r == name)
        if size >= 2:
            return {name}
    return {"main"} if "main" in regions else regions


def _clip(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 3].rsplit(" ", 1)[0] + "..."


REWRITE = "Not decided yet. These steps are copied from the page."


_COMMAND = re.compile(r"^(?:(?:run|type|execute)\s+)?(?:`|(?:pwd|ls|cd|sudo|npm|npx|pip|uv|brew|curl|git (?:log|clone|add|commit|push|pull))\b)", re.I)
_CODE = re.compile(r"[{}]|\w\(\)")


def _lead(text: str) -> str:
    """The first sentence, without asides, or nothing when it is a command for one machine. A list item is
    often a step followed by its explanation."""
    if _COMMAND.match(text) or _CODE.search(text):
        return ""
    text = re.sub(r"\s*\([^()]{0,200}\)", "", text).strip()
    first = re.split(r"(?<=[.!?])\s+(?=[A-Z\u2018\u201c\"'])", text)[0]
    if len(first) < 12:
        first = text
    return _clip(first.rstrip(".:").strip(), 120)


def draft_card(url: str, html: str) -> dict:
    """Draft a card from the page's structure: its longest ordered list, else its section headings.

    The draft is a starting point for the user to edit. It does not claim to understand the page."""
    page = _Page()
    page.feed(html)
    page.finish()
    where = _pick_region(page)
    blocks = [(t, x) for t, x, r in page.blocks if r in where]
    title = page.meta.get("citation_title") or page.meta.get("og:title") or \
        next((x for t, x, _ in page.blocks if t == "h1"), "")
    if not title:
        title = re.split(r"\s[|\\]\s", next((x for t, x, _ in page.blocks if t == "title"), ""))[0]
    title = _clip(" ".join(title.split()) or urlsplit(url).hostname or "Untitled page", 110)
    intro = next((x for t, x in blocks if t == "p" and len(x) > 60), "")
    lists = [[i for i in items if len(i) >= 8] for items, r in page.lists if r in where]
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
    leads = list(dict.fromkeys(x for x in map(_lead, best) if x))
    if len(leads) < 2:
        raise NotebookError("no list or headings on this page look like steps. Add the workflow by hand instead.")
    return {
        "name": title,
        "purpose": _clip(intro, 280) or f"Draft from {urlsplit(url).hostname}.",
        "when_to_use": REWRITE,
        "steps": [{"do": s, "done_when": ""} for s in leads[:15]],
        "source_type": "research",
        "citation_title": title,
        "citation_url": url,
        "tags": ["from-url"],
        "drafted_from": how,
    }
