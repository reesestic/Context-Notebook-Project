import httpx
import pytest

from notebook import urlfetch
from notebook.store import NotebookError

PAGE = """<html><head><title>Site | Post</title><script>alert(1)</script></head><body><nav><ol><li>Home page link</li>
<li>About this page</li><li>Contact page now</li><li>More and more</li></ol></nav><article><h1>Better harnesses</h1>
<p>This is a long enough introduction paragraph that explains what the workflow is for, in plain words.</p>
<ol><li>Write a feature list</li><li>Build one feature</li><li>Test it <b>end to end</b></li></ol></article></body></html>"""


@pytest.mark.parametrize("url", [
    "http://127.0.0.1/", "http://localhost/", "http://10.0.0.1/", "http://192.168.1.1/", "http://169.254.169.254/latest",
    "http://[::1]/", "http://[::ffff:127.0.0.1]/", "http://0.0.0.0/", "http://2130706433/",
    "file:///etc/passwd", "ftp://example.com/", "javascript:alert(1)", "http://user:pw@example.com/",
    "http://example.com:22/", "http://", "not a url",
])
def test_refuses_unsafe_urls(url):
    with pytest.raises(NotebookError):
        urlfetch.fetch(url)


def make(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


@pytest.fixture
def public(monkeypatch):
    def fake(host, port):
        if host in ("127.0.0.1", "localhost", "internal.test"):
            raise NotebookError(f"'{host}' is a private or local address.")
        return "93.184.216.34"
    monkeypatch.setattr(urlfetch, "resolve_public", fake)


def test_fetch_pins_the_checked_address(public):
    seen = {}

    def handler(req):
        seen.update(host=req.url.host, header=req.headers["host"], sni=req.extensions["sni_hostname"])
        return httpx.Response(200, html=PAGE)

    url, html = urlfetch.fetch("https://example.com/post", client=make(handler))
    assert seen == {"host": "93.184.216.34", "header": "example.com", "sni": "example.com"}
    assert "Better harnesses" in html and url == "https://example.com/post"


def test_redirect_to_private_address_is_refused(public):
    client = make(lambda r: httpx.Response(302, headers={"location": "http://internal.test/admin"}))
    with pytest.raises(NotebookError, match="private"):
        urlfetch.fetch("https://example.com/", client=client)


@pytest.mark.parametrize("response, message", [
    (httpx.Response(404), "404"), (httpx.Response(200, content=b"%PDF", headers={"content-type": "application/pdf"}), "not HTML"),
    (httpx.Response(200, content=b"x" * 3_100_000, headers={"content-type": "text/html"}), "larger"),
    (httpx.Response(302, headers={"location": "/"}), "redirects"),
])
def test_bad_responses(public, response, message):
    with pytest.raises(NotebookError, match=message):
        urlfetch.fetch("https://example.com/", client=make(lambda r: response))


def test_draft_uses_the_article_list_not_the_menu():
    card = urlfetch.draft_card("https://example.com/post", PAGE)
    assert card["name"] == "Better harnesses"
    assert [s["do"] for s in card["steps"]] == ["Write a feature list", "Build one feature", "Test it end to end"]
    assert card["citation_url"] == "https://example.com/post" and "alert" not in str(card)


def test_draft_falls_back_to_headings_and_refuses_empty_pages():
    html = "<main><h1>T</h1><h2>Plan first</h2><h2>Build small</h2><h2>References</h2></main>"
    card = urlfetch.draft_card("https://e.com", html)
    assert [s["do"] for s in card["steps"]] == ["Plan first", "Build small"]
    with pytest.raises(NotebookError, match="by hand"):
        urlfetch.draft_card("https://e.com", "<p>hello</p>")


def test_reference_lists_are_not_steps_and_spans_do_not_run_together():
    html = ('<main><h1>T</h1><h2><span>01</span><span>Why plan</span></h2><h2>Why plan</h2><h2>Build small</h2>'
            '<ol class="mw-references"><li>Smith, a long reference</li><li>Jones, another one</li><li>Third source here</li></ol></main>')
    assert [s["do"] for s in urlfetch.draft_card("https://e.com", html)["steps"]] == ["Why plan", "Build small"]
