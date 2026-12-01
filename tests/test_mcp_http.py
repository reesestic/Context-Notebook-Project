"""MCP over streamable HTTP, served by the same process as the web app."""

import socket
import threading
import time

import pytest
import uvicorn
from mcp import Client

from notebook.web.app import create_app


@pytest.fixture
def url(nb, project):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(create_app(nb), host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.02)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(5)


@pytest.mark.parametrize("mode", ["legacy", "auto"])
async def test_http_client_reads_and_writes(url, nb, project, mode):
    async with Client(f"{url}/mcp", mode=mode) as c:
        assert len((await c.list_tools()).tools) == 14
        r = await c.call_tool("add_entry", {"project": project, "kind": "note", "text": "over http"})
        assert not r.is_error
        brief = await c.call_tool("get_session_context", {"project": project})
    assert "over http" in brief.content[0].text
    assert nb.search("over http")[0]["text"] == "over http"
