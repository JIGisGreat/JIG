"""The wait after wrong tries (docs/architecture/sign-in/signing-in.md#signing-in): by address, an
IPv6 address by its /56, blocked after ten, and from everywhere, which lets in an address with
no wrong tries of its own, so a flood from elsewhere doesn't keep the owner out."""

from __future__ import annotations

from fastapi.testclient import TestClient
from test_sessions import PASSWORD, clock, engine, paths_in, set_up  # noqa: F401  (fixtures)

from jig.account import throttle, totp


def refused(t: throttle.Throttle, address: str) -> throttle.Refused:
    refusal = t.refusal(address)
    assert refusal is not None
    return refusal


def wait(t: throttle.Throttle, address: str) -> float | None:
    refusal = t.refusal(address)
    return refusal and refusal.retry_after


def test_the_throttle_by_address_and_from_everywhere():
    now = [0.0]
    blocked: list[str] = []
    t = throttle.Throttle(clock=lambda: now[0], on_block=blocked.append)
    for _ in range(3):
        t.failed("a")
    assert wait(t, "a") == 5 and wait(t, "b") is None
    # The waits triple up to five minutes.
    waits = []
    for _ in range(5):
        t.failed("a")
        waits.append(wait(t, "a"))
    assert waits == [15, 45, 135, 300, 300]
    # Forgotten after an hour; still counted toward the block for a day.
    now[0] += throttle.WINDOW + 1
    assert wait(t, "a") is None
    t.failed("a")
    t.failed("a")
    assert blocked == ["a"] and refused(t, "a").blocked


def test_from_everywhere_an_address_of_its_own_is_still_checked():
    now = [0.0]
    t = throttle.Throttle(clock=lambda: now[0])
    for n in range(throttle.FREE_TRIES_EVERYWHERE):
        t.failed(f"c{n}")
    # An address with no wrong try of its own isn't kept waiting by everyone else's: it's
    # checked on its turn, the first one now.
    assert wait(t, "owner") is None
    # One with a wrong try waits from its first, not its fourth, then for its turn.
    t.failed("typo")
    assert wait(t, "typo") == 5
    now[0] += 5
    assert wait(t, "typo") == throttle.TURN - 5
    now[0] = throttle.TURN
    assert wait(t, "typo") is None
    # With three, it waits as everyone's tries do too, the longer of the two.
    t.failed("typo")
    t.failed("typo")
    for n in range(3):
        t.failed(f"d{n}")
    assert wait(t, "typo") == throttle.MAX_WAIT
    assert wait(t, "c0") == throttle.TURN  # its own wait passed: the next turn
    # The flood ends: after an hour, the waits are as before.
    now[0] += throttle.WINDOW + 1
    assert wait(t, "typo") is None and wait(t, "c0") is None


def test_a_flood_of_addresses_gets_a_turn_each_and_no_more():
    """Hundreds of addresses, each with a wrong try or two, get one checked try every `TURN`
    seconds among them, and the wait from everyone's tries doesn't overflow."""
    now = [0.0]
    t = throttle.Throttle(clock=lambda: now[0])
    checked = 0
    # A thousand addresses, each asking every second for an hour.
    for second in range(int(throttle.WINDOW)):
        now[0] = float(second)
        for n in range(1000 if second == 0 else 20):
            address = f"10.{n // 250}.{n % 250}.{second % 7}"
            if t.refusal(address) is None:
                checked += 1
                t.failed(address)
    assert len(t.everywhere) == checked
    # The first twenty are free, then one a turn; never the thousands they asked for.
    assert checked <= throttle.FREE_TRIES_EVERYWHERE + throttle.WINDOW / throttle.TURN + 1
    # Hundreds of wrong tries in the hour: the wait is the longest, not an overflow.
    for n in range(800):
        t.failed(f"192.0.2.{n % 250}")
    assert throttle.backoff(len(t.everywhere), throttle.FREE_TRIES_EVERYWHERE) == throttle.MAX_WAIT
    assert isinstance(t.refusal("198.51.100.1"), throttle.Refused | type(None))


def test_the_owner_gets_a_turn_through_a_flood():
    """Through a flood, the owner from a new address is checked when their turn comes, after the
    addresses that asked before them; from one they signed in from before, at once."""
    now = [0.0]
    t = throttle.Throttle(clock=lambda: now[0], known=lambda a: a == "203.0.113.9")
    # Enough that everyone's wait is the longest, five minutes.
    for n in range(throttle.FREE_TRIES_EVERYWHERE + 5):
        t.failed(f"c{n}")
    # Five addresses of the flood ask first, then the owner.
    flood = [f"f{n}" for n in range(5)]
    waits = [wait(t, a) for a in flood]
    assert waits == [None, *[throttle.TURN * n for n in range(1, 5)]]
    t.failed("f0")
    owner = throttle.TURN * 5
    assert wait(t, "owner") == owner
    # The flood asks again and again; the owner's turn stays theirs, and no one takes it.
    for _ in range(10):
        for a in [f"g{n}" for n in range(50)]:
            wait(t, a)
        assert wait(t, "owner") == owner
    now[0] = owner
    assert wait(t, "owner") is None
    # A turn missed for longer than LATE is lost.
    now[0] = throttle.TURN * 4 + throttle.LATE + 1
    lost = wait(t, "f4")
    assert lost is not None and lost > throttle.LATE
    # From an address known to have signed in, no turn: only its own wrong tries count.
    assert wait(t, "203.0.113.9") is None and wait(t, "203.0.113.9") is None


def test_ipv6_is_counted_by_its_56():
    """Many hosts give a /56 or a /48: counted by the /64, one of them would be thousands of
    visitors."""
    now = [0.0]
    blocked: list[str] = []
    t = throttle.Throttle(clock=lambda: now[0], on_block=blocked.append)
    for n in range(throttle.BLOCK_AFTER):
        now[0] += throttle.MAX_WAIT
        t.failed(f"2001:db8:1:{n + 1:x}::1")  # a /64 each, in one /56
    assert blocked == ["2001:db8:1::/56"]
    assert refused(t, "2001:db8:1:ff:ffff::9").blocked
    assert wait(t, "2001:db8:1:100::1") is None  # another /56
    # An IPv4 address seen as IPv6 is the IPv4 address.
    t.failed("::ffff:192.0.2.1")
    assert t.failures["192.0.2.1"]


def test_the_open_endpoints_are_asked_at_a_rate_per_address():
    now = [0.0]
    asks = throttle.OpenAsks(clock=lambda: now[0])
    most, span = throttle.OPEN_ASKS
    for _ in range(most):
        assert asks.refusal("203.0.113.7") == 0
    assert asks.refusal("203.0.113.7") == span
    assert asks.refusal("203.0.113.8") == 0  # another address
    assert asks.refusal("2001:db8:1:2::1") == 0
    for _ in range(most):
        asks.refusal("2001:db8:1:3::1")  # the same /56
    assert asks.refusal("2001:db8:1:4::1") > 0
    # This machine's own aren't counted.
    assert all(asks.refusal("127.0.0.1") == 0 for _ in range(most * 2))
    now[0] += span
    assert asks.refusal("203.0.113.7") == 0


def test_a_right_sign_in_gets_through_a_flood(engine, tmp_path, clock):  # noqa: F811
    """Wrong sign-ins from many addresses (a trusted proxy's) don't keep the owner out."""
    paths = paths_in(tmp_path)
    with TestClient(engine(), client=("127.0.0.1", 50000)) as c:
        seed = set_up(c, paths)
        c.post("/api/account/sign-out")
        clock[0] += totp.STEP  # a code setup didn't use

        def sign_in(address: str, code: str):
            body = {"username": "Tim", "password": PASSWORD, "code": code}
            headers = {"x-forwarded-for": address}
            return c.post("/api/account/sign-in", json=body, headers=headers)

        for n in range(throttle.FREE_TRIES_EVERYWHERE + 1):
            assert sign_in(f"198.51.100.{n + 1}", "000000").status_code == 403
        # The everywhere back-off is on: the next new address waits its turn...
        refused = sign_in("198.51.100.99", "000000")
        assert refused.status_code == 429 and refused.json()["detail"]["code"] == "too_many_tries"
        # ...and an address with wrong tries waits its own.
        for _ in range(2):
            sign_in("198.51.100.1", "000000")
        assert sign_in("198.51.100.1", "000000").status_code == 429
        # The owner, from a new address, is checked on their turn, after the one before them.
        owner = sign_in("203.0.113.7", totp.code_at(seed, totp.step()))
        assert owner.status_code == 429
        assert int(owner.headers["retry-after"]) == 2 * throttle.TURN
        clock[0] += 2 * throttle.TURN
        assert sign_in("203.0.113.7", totp.code_at(seed, totp.step())).status_code == 200
        # From where they set up, a session's address, they'd not have waited at all.
        clock[0] += totp.STEP
        for n in range(5):
            sign_in(f"198.51.101.{n + 1}", "000000")
        here = c.post(
            "/api/account/sign-in",
            json={"username": "Tim", "password": PASSWORD, "code": totp.code_at(seed, totp.step())},
        )
        assert here.status_code == 200


def test_one_address_scripted_for_a_day_gets_a_few_dozen_guesses():
    """A script guessing from one address as fast as it's answered, for a day: three free, then
    waits, then blocked for six hours after ten, so a few dozen guesses at most."""
    now = [0.0]
    t = throttle.Throttle(clock=lambda: now[0])
    checked = 0
    for second in range(int(throttle.BLOCK_WINDOW)):
        now[0] = float(second)
        if t.refusal("198.51.100.7") is None:
            checked += 1
            t.failed("198.51.100.7")
    per_block = throttle.BLOCK_WINDOW / throttle.BLOCKED_FOR
    assert checked <= throttle.BLOCK_AFTER * per_block


def test_a_fresh_address_for_every_guess_is_held_to_the_turns():
    """A script with a new address for every guess, one every five seconds for a day: past the
    first twenty, one checked a turn among them all."""
    now = [0.0]
    t = throttle.Throttle(clock=lambda: now[0])
    checked = 0
    for n in range(int(throttle.BLOCK_WINDOW / 5)):
        now[0] = n * 5.0
        address = f"10.{n // 65536 % 256}.{n // 256 % 256}.{n % 256}"
        if t.refusal(address) is None:
            checked += 1
            t.failed(address)
    assert checked <= throttle.FREE_TRIES_EVERYWHERE + throttle.BLOCK_WINDOW / throttle.TURN + 1


def test_a_slow_spread_over_the_day_takes_turns():
    """Wrong tries spread thin from many addresses, never twenty in an hour, still bring in the
    turns once there are sixty in the day; the owner's known address is let through."""
    now = [0.0]
    floods: list[tuple[int, bool]] = []
    t = throttle.Throttle(
        clock=lambda: now[0],
        known=lambda a: a == "203.0.113.9",
        on_flood=lambda n, day: floods.append((n, day)),
    )
    hour = throttle.WINDOW
    for n in range(throttle.FREE_TRIES_DAY):
        now[0] = n * hour / (throttle.FREE_TRIES_EVERYWHERE - 5)
        assert t.refusal(f"10.0.1.{n}") is None
        t.failed(f"10.0.1.{n}")
    assert floods == [(throttle.FREE_TRIES_DAY, True)]
    now[0] += throttle.MAX_WAIT
    # A new address now takes its turn: the first is now, the next a turn later.
    assert wait(t, "10.0.2.1") is None
    assert wait(t, "10.0.2.2") == throttle.TURN
    # One with a wrong try waits from its first.
    t.failed("10.0.2.1")
    assert wait(t, "10.0.2.1") == throttle.FIRST_WAIT
    assert wait(t, "203.0.113.9") is None
    # A day on, it's forgotten.
    now[0] += throttle.BLOCK_WINDOW
    assert wait(t, "10.0.2.3") is None and wait(t, "10.0.2.4") is None


def test_bursts_are_told_of():
    now = [0.0]
    wrong: list[tuple[str, int]] = []
    floods: list[tuple[int, bool]] = []
    t = throttle.Throttle(
        clock=lambda: now[0],
        on_wrong=lambda a, n: wrong.append((a, n)),
        on_flood=lambda n, day: floods.append((n, day)),
    )
    for _ in range(5):
        t.failed("198.51.100.1")
    assert wrong == [("198.51.100.1", throttle.FREE_TRIES)]
    for n in range(throttle.FREE_TRIES_EVERYWHERE):
        t.failed(f"10.0.0.{n}")
    assert floods == [(throttle.FREE_TRIES_EVERYWHERE, False)]


def test_wrong_tokens_refuse_an_address_for_a_while():
    now = [0.0]
    refused_from: list[str] = []
    floods: list[int] = []
    tries = throttle.TokenTries(
        clock=lambda: now[0], on_wrong=refused_from.append, on_flood=floods.append
    )
    most, _ = throttle.MOST_WRONG_TOKENS
    for _ in range(most - 1):
        tries.failed("2001:db8:5::1")
    assert tries.refusal("2001:db8:5::2") == 0
    tries.failed("2001:db8:5:ff::3")  # the same /56
    assert refused_from == ["2001:db8:5::/56"]
    assert tries.refusal("2001:db8:5::9") == throttle.TOKENS_REFUSED_FOR
    assert tries.refusal("2001:db8:6::1") == 0
    now[0] += throttle.TOKENS_REFUSED_FOR
    assert tries.refusal("2001:db8:5::9") == 0
    # Everyone's, told of once an hour.
    for n in range(throttle.FLOOD_OF_TOKENS * 2):
        tries.failed(f"10.1.{n // 250}.{n % 250}")
    assert floods == [throttle.FLOOD_OF_TOKENS]


def test_a_flood_of_addresses_of_wrong_tokens_stays_bounded_and_cheap(monkeypatch):
    monkeypatch.setattr(throttle, "MOST_WAITING", 50)
    now = [0.0]
    tries = throttle.TokenTries(clock=lambda: now[0])
    # The address seen first keeps coming back: it's the one kept, not the first inserted.
    for n in range(500):
        now[0] += 0.001
        tries.failed("203.0.113.1")
        tries.failed(f"10.0.{n // 250}.{n % 250}")
    assert len(tries.wrong) <= 50 and "203.0.113.1" in tries.wrong
    assert len(tries.everywhere) == 1000  # a deque trimmed from its front, not rebuilt
    for n in range(500):  # each refused, so each is in `refused` too
        for _ in range(throttle.MOST_WRONG_TOKENS[0]):
            tries.failed(f"192.0.{n // 250}.{n % 250}")
    assert len(tries.refused) <= 50 and len(tries.wrong) <= 50
    now[0] += throttle.TOKENS_REFUSED_FOR + throttle.WINDOW
    tries.failed("198.51.100.1")
    assert len(tries.everywhere) == 1
