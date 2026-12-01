import pytest
from starlette.testclient import TestClient

from notebook.web.app import create_app, linkify


@pytest.fixture
def web(nb, project):
    with TestClient(create_app(nb), base_url="http://127.0.0.1:8765", follow_redirects=False) as client:
        yield client


@pytest.mark.parametrize("host", ["evil.example", "127.0.0.1.evil.example", "notebook.local:8765", ""])
def test_other_host_names_are_refused(web, host):
    assert web.get("/", headers={"host": host}).status_code == 403


@pytest.mark.parametrize("host", ["localhost:8765", "127.0.0.1:8765", "[::1]:8765"])
def test_local_names_work(web, host):
    assert web.get("/", headers={"host": host}).status_code == 200


@pytest.mark.parametrize("headers", [
    {"origin": "https://evil.example"}, {"origin": "null"}, {"origin": "http://127.0.0.1:9999"},
    {"sec-fetch-site": "cross-site"}, {"sec-fetch-site": "same-site"},
    {"origin": "http://127.0.0.1:8765", "sec-fetch-site": "cross-site"},
])
@pytest.mark.parametrize("path", ["/projects", "/p/demo-project/entries", "/mcp"])
def test_writes_from_other_sites_are_refused(web, headers, path):
    assert web.post(path, data={"name": "x", "kind": "note", "text": "x"}, headers=headers).status_code == 403


def test_own_writes_work(web):
    r = web.post("/projects", data={"name": "ok"}, headers={"origin": "http://127.0.0.1:8765", "sec-fetch-site": "same-origin"})
    assert r.status_code == 303


def test_stored_markup_is_escaped(web, nb, project):
    nb.add_entry(project, "note", "<script>alert(1)</script> <img src=x onerror=alert(1)>")
    for path in (f"/p/{project}", f"/p/{project}/timeline", f"/p/{project}/brief", "/search?q=script"):
        text = web.get(path).text
        assert "<script>alert" not in text and "<img src=x" not in text, path


def test_search_text_is_escaped(web):
    assert "<b>hi" not in web.get("/search?q=<b>hi").text


@pytest.mark.parametrize("text", ["javascript:alert(1)", "data:text/html,x", 'https://a.example/" onmouseover="x'])
def test_links_stay_links(text):
    html = str(linkify(text))
    assert "javascript:" not in html.split("href=")[-1] or "href" not in html
    assert 'onmouseover="x' not in html


def test_back_never_leaves_the_site(web):
    r = web.post("/p/nope/entries", data={"kind": "note", "text": "x"}, headers={"referer": "https://evil.example/x"})
    assert r.headers["location"].startswith("/")
    r = web.post("/p/nope/entries", data={"kind": "note", "text": "x"}, headers={"referer": "http://127.0.0.1:8765//evil.example"})
    assert r.headers["location"] == "/"


def test_security_headers(web):
    h = web.get("/").headers
    assert "default-src 'none'" in h["content-security-policy"] and h["x-frame-options"] == "DENY"
    assert "unsafe" not in h["content-security-policy"]
