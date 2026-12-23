"""Forms on published pages (docs/library/sites/forms.md#forms): what a Form takes, a submission
checked against it, the public server's challenge, proof of work, trap and limits, the inbox it
leaves submissions in, and the engine taking them into the site's table and firing Form submitted
triggers."""

from __future__ import annotations

import asyncio
import json
from typing import Any
from urllib.parse import urlencode

import pytest
from helpers import make_ops, state
from starlette.testclient import TestClient
from test_agents import client
from test_sites import Publishing, a_page, publishing, shot

from jig.automations import Automation, Trigger, describe
from jig.operations import Unavailable
from jig.operations import forms as form_ops
from jig.sites import forms, inbound, public
from jig.sites.forms import Form, Refused

CONTACT = {
    "id": "c1",
    "name": "Contact",
    "fields": [
        {"name": "Name", "kind": "text", "required": True},
        {"name": "Email", "kind": "email", "required": True},
        {"name": "Message", "kind": "textarea"},
        {"name": "Topic", "kind": "select", "options": ["Work", "Play"]},
        {"name": "Seats", "kind": "number", "min": 1, "max": 4},
        {"name": "News", "kind": "checkbox"},
    ],
}
FILLED = {"Name": "Ana", "Email": "ana@example.org", "Message": "Hi\nthere", "Topic": "Work"}


def form_shot(**form) -> dict:
    return {**shot('<form data-jig-form="c1"></form>'), "forms": [{**CONTACT, **form}]}


def sent(**fields) -> dict[str, list[str]]:
    return {k: [v] for k, v in {**FILLED, **fields}.items()}


def test_a_submission_is_checked_against_its_form():
    f = Form.model_validate(CONTACT)
    got = forms.checked(f, {**sent(Seats="2", News="on"), "Other": ["x"]})
    assert got == {**FILLED, "Seats": 2, "News": True}
    assert forms.checked(f, sent(Name="  Ana   Lee "))["Name"] == "Ana Lee"
    for wrong in (
        sent(Name=""),
        sent(Email="ana"),
        sent(Topic="Other"),
        sent(Seats="9"),
        sent(Seats="nan"),
        sent(Message="x" * (forms.MOST_LINES + 1)),
        {**sent(), "Name": ["a", "b"]},
    ):
        with pytest.raises(Refused):
            forms.checked(f, wrong)
    # A field can't be named as the record's own or the form's hidden ones.
    for name in ("form", "Page", "_jig_token", "website"):
        with pytest.raises(ValueError):
            Form.model_validate({**CONTACT, "fields": [{"name": name}]})
    assert Form.model_validate({**CONTACT, "then": "thanks"}).then == "/thanks/"
    # Or a web address, whole; anything else isn't one.
    web = "https://example.org/thanks?from=form"
    assert Form.model_validate({**CONTACT, "then": f" {web} "}).then == web
    for wrong in ("../x", "javascript:alert(1)", "https://a b"):
        with pytest.raises(ValueError):
            Form.model_validate({**CONTACT, "then": wrong})


def solved(token: str) -> str:
    n = 0
    while not forms.worked(token, str(n)):
        n += 1
    return str(n)


def test_the_proof_of_work_and_its_challenge():
    key = b"k" * 32
    token = forms.challenge(key, "s1", 1000.0)
    nonce = solved(token)
    assert forms.proved(key, token, nonce, "s1", 1010.0) == 1000.0
    for args, why in (
        ((key, token, nonce, "s1", 1001.0), "too soon"),
        ((key, token, nonce, "s1", 1000.0 + forms.LATEST + 1), "too old"),
        ((key, token, nonce, "s2", 1010.0), "another site's"),
        ((b"x" * 32, token, nonce, "s1", 1010.0), "didn't make"),
        ((key, token, str(int(nonce) + 1), "s1", 1010.0), "work"),
    ):
        if why == "work" and forms.worked(token, args[2]):
            continue
        with pytest.raises(Refused, match=why):
            forms.proved(*args)


def served(tmp_path, gives: dict, **site):
    ops, key, _ = publishing(tmp_path, **site)
    ops.renderer = Publishing(ops, gives)
    asyncio.run(ops.publish_page(key, a_page(ops), "/contact/"))
    app = public.Public(ops.sites.folder, ops.sites.public, ops.paths.forms)
    clock = [10_000.0]
    app.inbound.clock = lambda: clock[0]
    c = TestClient(app, base_url="http://localhost", follow_redirects=False, client=("1.2.3.4", 1))
    return ops, ops.get_site(key), c, clock


def post(c: TestClient, at: str, token: str, **fields) -> Any:
    body = {
        **FILLED,
        forms.FORM: "c1",
        forms.PAGE: "/contact/",
        forms.TOKEN: token,
        forms.NONCE: solved(token),
        **fields,
    }
    headers = {"content-type": "application/x-www-form-urlencoded"}
    return c.post(f"{at}/_form", content=urlencode(body), headers=headers)


def test_the_public_server_takes_a_form_into_the_inbox(tmp_path):
    ops, site, c, clock = served(tmp_path, form_shot())
    at = f"/{site['id']}"
    assert site["pages"][0]["forms"][0]["name"] == "Contact"
    page = c.get(f"{at}/contact/").text
    assert "form-action 'self'" in c.get(f"{at}/contact/").headers["content-security-policy"]
    assert '.js" defer></script>' in page
    asked = c.get(f"{at}/_form")
    assert asked.headers["cache-control"] == "no-store"
    token = asked.json()["token"]
    assert asked.json()["bits"] == forms.BITS
    # Too soon after the challenge, back to the page to say it wasn't sent.
    early = post(c, at, token)
    assert (early.status_code, early.headers["location"]) == (303, f"{at}/contact/#jig-failed-c1")
    clock[0] += 5
    done = post(c, at, token)
    assert (done.status_code, done.headers["location"]) == (303, f"{at}/contact/#jig-sent-c1")
    [(sid, path)] = forms.waiting(ops.paths.forms)
    got = json.loads(path.read_text())
    assert (sid, got["form"], got["page"]) == (site["id"], "Contact", "/contact/")
    assert got["fields"]["Email"] == "ana@example.org" and "1.2.3.4" not in path.read_text()
    # Its challenge is used once; the trap filled in, or a field wrong, isn't taken.
    assert "failed" in post(c, at, token).headers["location"]
    for wrong in ({forms.TRAP: "spam.example"}, {"Email": "nope"}):
        token = c.get(f"{at}/_form").json()["token"]
        clock[0] += 5
        assert "failed" in post(c, at, token, **wrong).headers["location"]
    assert len(forms.waiting(ops.paths.forms)) == 1
    # What isn't a form of the page's is a 404; too big, a 413; not a form's body, a 415.
    token = c.get(f"{at}/_form").json()["token"]
    clock[0] += 5
    assert post(c, at, token, **{forms.FORM: "c2"}).status_code == 404
    form = {"content-type": "application/x-www-form-urlencoded"}
    big = c.post(f"{at}/_form", content=b"x" * (forms.MOST_BODY + 1), headers=form)
    assert big.status_code == 413
    as_json = c.post(f"{at}/_form", json={}, headers={"content-type": "application/json"})
    assert as_json.status_code == 415


def test_a_form_names_where_it_goes_and_one_address_is_limited(tmp_path):
    ops, site, c, clock = served(tmp_path, form_shot(then="/thanks/"))
    at = f"/{site['id']}"
    statuses = []
    for _ in range(7):
        token = c.get(f"{at}/_form").json()["token"]
        clock[0] += 5
        statuses.append(post(c, at, token).headers["location"])
    assert statuses[:5] == [f"{at}/thanks/"] * 5
    assert all("failed" in s for s in statuses[5:])
    assert len(forms.waiting(ops.paths.forms)) == 5
    # A page with no form takes none.
    assert c.get(f"/{site['id']}/x/_form").status_code == 404


def test_a_form_may_send_a_visitor_on_to_a_web_address(tmp_path):
    ops, site, c, clock = served(tmp_path, form_shot(then="https://example.org/thanks/"))
    at = f"/{site['id']}"
    token = c.get(f"{at}/_form").json()["token"]
    clock[0] += 5
    assert post(c, at, token).headers["location"] == "https://example.org/thanks/"


@pytest.mark.parametrize(
    ("address", "counted"),
    [
        ("203.0.113.9", "203.0.113.9"),
        ("2001:db8:1:2:3:4:5:6", "2001:db8:1:2::/64"),
        ("::ffff:203.0.113.9", "203.0.113.9"),
        ("testclient", "testclient"),
    ],
)
def test_an_ipv6_visitor_is_counted_by_their_network(address, counted):
    assert inbound.visitor(address) == counted


def test_a_sites_limit_counts_visitors_not_submissions():
    """A few visitors can't use up a site's limit for everyone else: it counts visitors, and one
    counted already is let in while new ones wait for the hour to pass."""
    most, span = inbound.PER_SITE
    limit = inbound.Visitors(most, span)
    for n in range(most):
        for _ in range(5):
            assert not limit.full("s", f"v{n}", 0.0)
            limit.add("s", f"v{n}", 0.0)
    assert limit.full("s", "new", 1.0) and not limit.full("s", "v0", 1.0)
    assert not limit.full("other", "new", 1.0)
    assert not limit.full("s", "new", span + 1)


def test_taking_them_goes_on_past_a_database_that_cant_be_reached(tmp_path, monkeypatch):
    ops = make_ops(tmp_path)
    tries: list[int] = []

    async def take() -> list[str]:
        tries.append(1)
        if len(tries) == 1:
            raise Unavailable("The database isn't running")
        if len(tries) == 2:
            raise RuntimeError("something else")
        raise asyncio.CancelledError

    monkeypatch.setattr(ops, "take_submissions", take)
    monkeypatch.setattr(form_ops, "FORM_TICK", 0)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(ops.watch_forms())
    assert len(tries) == 3


def call(c: TestClient, fn, *args) -> Any:
    assert c.portal is not None
    return c.portal.call(fn, *args)


def test_the_engine_takes_them_into_the_table_and_fires_triggers(tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        site = call(c, ops.create_site, {"name": "Blog"})
        assert site["submissions"] == "submissions"
        assert call(c, ops.create_site, {"name": "Shop"})["submissions"] == "submissions_2"
        fired: list[tuple[str, dict]] = []
        ops.automations.fire_safely = lambda a, t, event: fired.append((a.name, event))
        for name, trigger in (
            ("Any", {"kind": "form_submitted"}),
            ("Contact here", {"kind": "form_submitted", "sites": [site["key"]], "match": "cont"}),
            ("Orders", {"kind": "form_submitted", "match": "Order"}),
            ("Elsewhere", {"kind": "form_submitted", "sites": ["other"]}),
        ):
            a = Automation.model_validate({"name": name, "triggers": [trigger]})
            ops.automations.items[a.id] = a
        submission = {
            "at_ns": 1,
            "received": "2026-11-19T10:00:00+00:00",
            "form": "Contact",
            "component": "c1",
            "page": "/contact/",
            "fields": {"Name": "Ana"},
        }
        sub = forms.put(ops.paths.forms, site["id"], submission)
        forms.put(ops.paths.forms, "gone", submission)
        [rid] = call(c, ops.take_submissions)
        assert rid == f"submissions:{sub}"
        record = call(c, ops.get_record, rid)
        assert (record["Name"], record["form"], record["page"]) == ("Ana", "Contact", "/contact/")
        assert sorted(n for n, _ in fired) == ["Any", "Contact here"]
        assert fired[0][1]["fields"] == {"Name": "Ana"} and fired[0][1]["site"] == site["key"]
        assert forms.waiting(ops.paths.forms) == []
        # One taken already, before JIG stopped, isn't taken twice.
        forms.put(ops.paths.forms, site["id"], submission)
        path = forms.waiting(ops.paths.forms)[0][1]
        path.rename(path.with_name(f"{sub}.json"))
        path.with_name(f"{sub}.json").write_text(json.dumps({**submission, "id": sub}))
        fired.clear()
        assert call(c, ops.take_submissions) == [rid]
        assert fired == []


def test_a_form_trigger_in_words():
    t = Trigger.model_validate({"kind": "form_submitted", "sites": ["site:s1"], "match": " Ask "})
    assert t.dump() == {"id": t.id, "kind": "form_submitted", "sites": ["s1"], "match": "Ask"}
    assert str(describe(t, {"s1": "Blog"})) == "when a visitor sends “Ask” on Blog"
    assert str(describe(Trigger(kind="form_submitted"))) == "when a visitor sends a form"


def test_a_form_and_a_site_take_only_so_many_from_many_visitors(tmp_path, monkeypatch):
    """Visitors from many addresses, each under its own limit, still meet the form's in an hour
    and the site's in a day (docs/architecture/safeguards/automated-attacks.md#forms)."""
    monkeypatch.setattr(forms, "BITS", 2)
    monkeypatch.setattr(inbound, "PER_FORM", (3, 3600.0))
    monkeypatch.setattr(inbound, "PER_SITE_DAY", (5, 86400.0))
    ops, site, c, clock = served(tmp_path, form_shot())
    at = f"/{site['id']}"

    def from_(n: int) -> str:
        visitor = TestClient(
            c.app,
            base_url="http://localhost",
            follow_redirects=False,
            client=(f"203.0.113.{n}", 1),
        )
        token = visitor.get(f"{at}/_form").json()["token"]
        clock[0] += 5
        return post(visitor, at, token).headers["location"]

    got = [from_(n) for n in range(4)]
    assert ["sent" in g for g in got] == [True, True, True, False]
    clock[0] += 3600
    got = [from_(n) for n in range(10, 13)]
    assert ["sent" in g for g in got] == [True, True, False]
    assert len(forms.waiting(ops.paths.forms)) == 5


def test_a_full_sites_server_says_so_plainly(tmp_path):
    ops, site, c, clock = served(tmp_path, form_shot())
    at = f"/{site['id']}"
    forms.mark_full(ops.paths.forms, site["id"], True)
    token = c.get(f"{at}/_form").json()["token"]
    clock[0] += 5
    full = post(c, at, token)
    assert (full.status_code, full.text) == (503, inbound.FULL_TEXT)
    assert forms.waiting(ops.paths.forms) == []


def test_a_sites_submissions_are_capped_and_the_owner_told(tmp_path, monkeypatch):
    monkeypatch.setattr(forms, "MOST_KEPT", 2)
    monkeypatch.setattr(forms, "ROOM", 1)  # room again below 1: the cap less this
    with client(tmp_path) as c:
        ops = state(c).ops
        site = call(c, ops.create_site, {"name": "Blog"})
        for n in range(5):
            submission = {"at_ns": n + 1, "form": "Contact", "page": "/", "fields": {"N": n}}
            forms.put(ops.paths.forms, site["id"], submission)
        told = []
        marked = ops._submissions_full

        async def counting(s, full):
            told.append(full)
            await marked(s, full)

        monkeypatch.setattr(ops, "_submissions_full", counting)
        made = call(c, ops.take_submissions)
        # The site found full is looked at once, however many are waiting.
        assert len(made) == 2 and len(forms.waiting(ops.paths.forms)) == 3
        assert told == [True]
        assert forms.is_full(ops.paths.forms, site["id"])
        [notice] = call(c, ops.list_notifications)
        assert notice["title"] == "“Blog”'s forms are full"
        said = [e["message"] for e in state(c).log.entries if e["level"] == "warning"]
        assert any("keeps 2 submissions" in m for m in said)
        # Taken again later, it's still full: nothing more is taken, and no one told twice.
        assert call(c, ops.take_submissions) == []
        assert len(call(c, ops.list_notifications)) == 1
        # One deleted isn't room: it stays marked, so the notice doesn't come again per deletion.
        call(c, ops.delete_record, made[0])
        ops._room_looked = -form_ops.FULL_LOOK
        call(c, ops.look_for_room)
        assert forms.is_full(ops.paths.forms, site["id"])
        # Room to spare, there's room: unmarked, and what waited is taken.
        call(c, ops.delete_record, made[1])
        ops._room_looked = -form_ops.FULL_LOOK
        call(c, ops.look_for_room)
        assert not forms.is_full(ops.paths.forms, site["id"])
        assert len(call(c, ops.take_submissions)) == 2


def test_one_home_with_many_v6_networks_is_one_visitor_to_a_site(tmp_path, monkeypatch):
    """A site counts the visitors it takes at an IPv6 address's /56, so a home with many /64s
    is one; each /64 still has its own window (docs/library/sites/forms.md#limits-and-trust)."""
    monkeypatch.setattr(forms, "BITS", 2)
    monkeypatch.setattr(inbound, "PER_SITE", (2, 3600.0))
    ops, site, c, clock = served(tmp_path, form_shot())
    at = f"/{site['id']}"

    def from_(address: str) -> bool:
        visitor = TestClient(
            c.app, base_url="http://localhost", follow_redirects=False, client=(address, 1)
        )
        token = visitor.get(f"{at}/_form").json()["token"]
        clock[0] += 5
        return "sent" in post(visitor, at, token).headers["location"]

    home = [f"2001:db8:aa:{n:02x}::1" for n in (1, 2, 3, 4)]  # four /64s of one /56
    assert [from_(a) for a in home] == [True] * 4
    assert from_("2001:db8:bb:1::1")  # a second visitor
    assert not from_("2001:db8:cc:1::1")  # a third is past the site's two
    assert from_("2001:db8:aa:05::1")  # the home, counted already, still is taken
