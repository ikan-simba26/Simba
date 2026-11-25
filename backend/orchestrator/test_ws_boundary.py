"""Who may drive SIMBA over its WebSocket (2026-11-24, the reliability sprint,
Mission 4).

`/ws` accepted any connection. WebSockets are not held by the browser's
same-origin rule: any web page open in the person's own browser, or the
website in SIMBA's hidden view, could open `ws://127.0.0.1:<port>/ws` and ask
SIMBA to carry out a task. Now:

* a connection that says it comes from a web page (an `Origin` header) is
  accepted only from the overlay itself: a file the app loaded (`file://`,
  `null`) or this machine's own development server (`localhost`,
  `127.0.0.1`). Anything else is closed before a word is said (code 1008).
* when the app started the backend with a launch token (`SIMBA_WS_TOKEN`,
  made fresh by `frontend/electron/backend.ts` for each launch), a connection
  must bring it (`/ws?token=…`), compared in constant time.

A connection with no `Origin` (a test, a script on this machine) is not a web
page and is let through when there is no token, as before.
"""

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend.orchestrator import app as app_module


def opens(path: str = "/ws", origin: str | None = None) -> bool:
    headers = {"origin": origin} if origin is not None else {}
    accepted: bool | None = None
    with TestClient(app_module.app) as client:
        try:
            with client.websocket_connect(path, headers=headers) as ws:
                accepted = ws.receive_json().get("type") == "history.offered"
        except WebSocketDisconnect as closed:
            # Leaving an accepted socket is the overlay closing it (1000);
            # a refusal comes before the first message, as 1008.
            if accepted is None:
                assert closed.code == 1008, closed.code
                return False
    return bool(accepted)


@pytest.fixture(autouse=True)
def no_token(monkeypatch):
    monkeypatch.delenv("SIMBA_WS_TOKEN", raising=False)


def test_a_web_page_elsewhere_cannot_drive_simba() -> None:
    assert not opens(origin="https://evil.example")
    assert not opens(origin="https://www.readings.com.pk")
    assert not opens(origin="http://localhost.evil.example")


def test_the_overlay_and_this_machine_can() -> None:
    assert opens()                                   # no Origin: a test or a script
    assert opens(origin="null")                      # the overlay, loaded from a file
    assert opens(origin="file://")
    assert opens(origin="http://localhost:5173")     # the development server
    assert opens(origin="http://127.0.0.1:5173")


def test_with_a_launch_token_only_a_connection_that_brings_it_is_accepted(monkeypatch) -> None:
    monkeypatch.setenv("SIMBA_WS_TOKEN", "s3cret-launch-token")
    assert not opens()
    assert not opens("/ws?token=wrong", origin="null")
    assert opens("/ws?token=s3cret-launch-token", origin="null")
    # The token does not let a foreign page in.
    assert not opens("/ws?token=s3cret-launch-token", origin="https://evil.example")
