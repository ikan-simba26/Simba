"""Saved details, several of each, never assumed (2026-11-18, Raham).

SIMBA is personal to one user. They may keep several addresses, phones and
emails, and several accounts per website. With more than one, or for an
address, the choice is theirs: buttons for the kept ones and "A new address".
A new address is typed for that order alone — its name and phone too — and
only the address is offered to be kept, as one of the user's own. Nothing
kept reaches a model.
"""

import asyncio
import base64
import functools
import http.server
import json
import socketserver
import threading
from pathlib import Path

import pytest
from playwright.async_api import async_playwright

from backend.orchestrator import profile, voice
from backend.orchestrator.llm import Action
from backend.orchestrator.llm_loop import NEW_DETAIL_ID, OpenGoalPlanner
from backend.orchestrator.loop import Task, _Run, carry_out
from backend.orchestrator.plan import About
from backend.orchestrator.test_live_doing import element_id
from backend.orchestrator.test_verification import FakeConnection
from backend.orchestrator.vault import Credentials, Vault, VaultUnavailable, encrypt

try:
    encrypt(b"x")
    HAS_VAULT = True
except VaultUnavailable:
    HAS_VAULT = False
needs_vault = pytest.mark.skipif(not HAS_VAULT, reason="DPAPI is Windows only")

HOME = "House 12 Street 4 Testtown"
OFFICE = "Floor 3 Plaza 9 Worktown"
NEW = "Flat 7 Garden Road Othertown"
OTHER_NAME = "Somebody Else"

FORM = """<!doctype html><html><head><title>Checkout</title></head><body>
<h1>Delivery</h1>
<label for="address">Delivery address</label> <input id="address" name="address">
<label for="fullname">Full name</label> <input id="fullname" name="fullname">
<button onclick="document.body.innerHTML = '<h2>Review</h2><p>Ready to order</p>';">Continue</button>
</body></html>"""


@needs_vault
def test_a_file_from_before_is_read_and_a_second_address_is_kept_beside_the_first(tmp_path):
    path = tmp_path / "profile.json"
    path.write_text(json.dumps({"profile": base64.b64encode(
        encrypt(json.dumps({"address": HOME, "phone": "03001234567"}).encode())).decode()}))
    kept = profile.ProfileVault(path)
    assert kept.get("address") == HOME
    kept.put("address", OFFICE, label="Office")
    assert kept.get("address") is None            # two: the person's to choose
    assert [name for name, _ in kept.options("address")] == [profile.short_form(HOME), "Office"]
    assert kept.get("phone") == "03001234567"     # still one: typed without asking
    kept.put("address", HOME.upper())             # the same one again is not kept twice
    assert len(kept.options("address")) == 2


@needs_vault
def test_several_accounts_for_one_website_none_chosen_by_simba(tmp_path):
    vault = Vault(tmp_path / "vault.json")
    site = "https://shop.example/login"
    vault.put(site, Credentials("me@example.com", "pw-one"))
    assert vault.get(site).username == "me@example.com"
    vault.put(site, Credentials("work@example.com", "pw-two"))
    assert vault.get(site) is None
    assert [c.username for c in vault.accounts(site)] == ["me@example.com", "work@example.com"]
    assert vault.get(site, "work@example.com").password == "pw-two"
    vault.put(site, Credentials("work@example.com", "pw-three"))   # same name: replaced
    assert len(vault.accounts(site)) == 2
    assert vault.forget(site, "me@example.com")
    assert vault.get(site).username == "work@example.com"


@pytest.fixture(scope="module")
def site(tmp_path_factory) -> str:
    folder: Path = tmp_path_factory.mktemp("form")
    (folder / "form.html").write_text(FORM, encoding="utf-8")
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(folder))
    server = socketserver.TCPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}/form.html"
    server.shutdown()


class Filler:
    label = "Gemini"

    def __init__(self) -> None:
        self.sent: list[str] = []
        self.done: list[str] = []

    async def decide(self, system_prompt, page, goal, feedback=None, history=None):
        self.sent.append("\n".join([page, feedback or "", *(history or [])]))
        if "Ready to order" in page:
            return Action(action="answer", element_id=0, value="Ready to order",
                          reasoning="Done.")
        for words in ("Delivery address", "Full name"):
            if words not in self.done:
                self.done.append(words)
                return Action(action="type", element_id=element_id(page, words), value=None,
                              reasoning="The person's own detail.")
        return Action(action="click", element_id=element_id(page, "Continue"),
                      reasoning="Go on.")


class Chooser(FakeConnection):
    """Answers "which address" with `pick`, types what a box asks for."""

    def __init__(self, pick: str) -> None:
        super().__init__()
        self.pick = pick

    async def receive(self, message_type, step_index=None, on_other=None):
        response = await super().receive(message_type, step_index, on_other)
        step = next((p for kind, p in reversed(self.sent) if kind == "step.presented"), {})
        payload = response["payload"]
        ids = [a["id"] for a in step.get("actions", [])]
        if NEW_DETAIL_ID in ids:
            payload["action_id"] = (NEW_DETAIL_ID if self.pick == "new" else
                                    next(a["id"] for a in step["actions"]
                                         if a["label"] == self.pick))
        payload["input_values"] = {f["id"]: (NEW if f["id"] == "address" else OTHER_NAME)
                                   for f in step.get("fields", [])}
        return response


def run(url, provider, connection):
    task = Task(goal="Order the book, deliver it", estimated_steps=8, success=None,
                about=About())

    async def go():
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            page = await browser.new_page(viewport={"width": 1280, "height": 800})
            try:
                run_ = _Run(page, connection, None, None)
                await run_.open(task.goal, task.estimated_steps, url)
                await carry_out(run_, OpenGoalPlanner(provider, task), task)
            finally:
                await browser.close()
    asyncio.run(go())


@needs_vault
def test_a_kept_address_is_chosen_by_the_person_and_typed_by_simba(site, tmp_path,
                                                                   monkeypatch):
    path = tmp_path / "profile.json"
    monkeypatch.setenv("SIMBA_PROFILE", str(path))
    kept = profile.ProfileVault(path)
    kept.put("address", HOME, label="Home")
    kept.put("address", OFFICE, label="Office")
    kept.put("name", "Raham Test")
    provider, person = Filler(), Chooser("Office")
    run(site, provider, person)
    asked = next(s for s in person.of("step.presented")
                 if any(a["id"] == NEW_DETAIL_ID for a in s["actions"]))
    labels = [a["label"] for a in asked["actions"]]
    assert labels[:3] == ["Home", "Office", voice.new_detail("address")]
    assert "task.completed" in person.types()
    for prompt in provider.sent:   # nothing kept reaches a model
        assert HOME not in prompt and OFFICE not in prompt and "Raham Test" not in prompt


@needs_vault
def test_a_new_address_is_for_this_order_its_name_is_not_taken_from_the_kept_one(
        site, tmp_path, monkeypatch):
    path = tmp_path / "profile.json"
    monkeypatch.setenv("SIMBA_PROFILE", str(path))
    kept = profile.ProfileVault(path)
    kept.put("address", HOME, label="Home")
    kept.put("name", "Raham Test")
    provider, person = Filler(), Chooser("new")
    run(site, provider, person)
    steps = person.of("step.presented")
    typed = [s for s in steps if s.get("fields")]
    # The address and then the name were both asked: the kept name was not used.
    assert [s["fields"][0]["id"] for s in typed] == ["address", "fullname"]
    # Only the address is offered to be kept, as one of the person's own.
    assert any(a["id"] == voice.REMEMBER_ID for a in typed[0]["actions"])
    assert not any(a["id"] == voice.REMEMBER_ID for a in typed[1]["actions"])
    for prompt in provider.sent:
        assert NEW not in prompt and OTHER_NAME not in prompt and "Raham Test" not in prompt
