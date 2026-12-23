"""What's left of a process run in a container, ended
(docs/editors/containers/logs-and-console.md#ending-what-runs): Docker has no call that ends an
exec'd process, and the `Pid` its exec inspect gives is the host's, in the host's PID namespace,
which JIG can't signal from where it runs (often a container of its own) and which means nothing
inside the container. So each process is started with `execs.MARK` set to a token of its own, and a
small `sh` script run in the container finds every process whose environment has it, and each child
of one by its `PPid`, and signals them: TERM, then KILL for what's left after `GRACE`. It runs as
the exec's own user, since root without CAP_SYS_PTRACE (which Docker and Podman don't grant) can't
read another user's environments, and as root when that finds nothing or fails, for a process that
changed user. Exec inspect's `Running` says when the process itself has ended. A container with no
shell can't run the script, and what runs there is said to be maybe still running, never claimed
stopped."""

from __future__ import annotations

import asyncio

from . import execs
from .client import Api
from .errors import Missing, Refused, Unreachable

# How it went: nothing was left (`gone`), TERM ended it (`ended`), KILL did (`killed`), it's
# still there or JIG couldn't tell (`left`), or the container has no shell to end it with.
GONE, ENDED, KILLED, LEFT, NO_SHELL = "gone", "ended", "killed", "left", "no_shell"

# Seconds given to TERM, then to KILL, before what's left is said to be left.
GRACE = 2.0
KILL_WAIT = 1.0
# Seconds a process is given to end by itself first, as a shell does when its input closes.
EOF_WAIT = 0.5
# Seconds between looks.
POLL = 0.1

# $1 the signal (0 only lists), $2 the token: the processes marked with it and their children,
# signalled, then `found` printed when there were any, and those still there that aren't zombies,
# one per line. An unreadable `PPid` matches nothing. Plain sh, with
# only `cat` from outside it (busybox's will do): `$(cat …)` drops the environment's NULs, which
# leaves the token whole to match. Bash, some images' sh, warns as it drops them: stderr is shut.
SCRIPT = r"""
exec 2>/dev/null
sig=$1 mark=$2 found=
for d in /proc/[0-9]*; do
  case "$(cat "$d/environ")" in *"$mark"*) found="$found ${d#/proc/}";; esac
done
more=1
while [ -n "$found" ] && [ -n "$more" ]; do
  more=
  for d in /proc/[0-9]*; do
    p=${d#/proc/}
    case " $found " in *" $p "*) continue;; esac
    pp=
    while read -r k v _; do [ "$k" = PPid: ] && { pp=$v; break; }; done <"$d/status"
    [ -n "$pp" ] && case " $found " in *" $pp "*) found="$found $p" more=1;; esac
  done
done
[ -n "$found" ] && echo found && kill -"$sig" $found
for p in $found; do
  st=
  while read -r k v _; do [ "$k" = State: ] && { st=$v; break; }; done <"/proc/$p/status"
  [ -n "$st" ] && [ "$st" != Z ] && echo "$p"
done
exit 0
"""


# The users a script needn't run as twice: root's.
ROOT = ("0", "root")
FOUND = "found"


async def _script(api: Api, made: execs.Made, signal: str, user: str) -> tuple[bool, list[str]]:
    """The script run as `user`: whether it found any, and those still there."""
    found = {"id": made.container, "name": made.name}
    argv = [execs.SH, "-c", SCRIPT, "sh", signal, f"{execs.MARK}={made.mark}"]
    script = await execs.create(api, found, argv, tty=False, user=user)
    output = execs.Output()
    await execs.run(api, script, output)
    said = output.text("stdout").split()
    return FOUND in said, [p for p in said if p != FOUND]


async def _signal(api: Api, made: execs.Made, signal: str) -> list[str]:
    """Send `signal` to what's marked as `made` and its children: those still there. As the
    exec's own user first, then as root when that found nothing or failed."""
    if made.user.split(":")[0] not in ROOT:
        try:
            found, left = await _script(api, made, signal, made.user)
            if found:
                return left
        except Refused:
            pass
    return (await _script(api, made, signal, "0"))[1]


async def _gone_within(api: Api, made: execs.Made, signal: str, seconds: float) -> bool:
    """Whether it and its children are gone within `seconds` of `signal`."""
    loop = asyncio.get_running_loop()
    until = loop.time() + seconds
    left = await _signal(api, made, signal)
    while left or await execs.running(api, made.id):
        if loop.time() >= until:
            return False
        await asyncio.sleep(POLL)
        left = await _signal(api, made, "0")
    return True


async def end(api: Api, made: execs.Made, shell: bool, wait: float = 0.0) -> str:
    """End what's left of `made`, given `wait` seconds to end by itself first; how it went.
    `shell` is whether the container has one to run the script."""
    loop = asyncio.get_running_loop()
    until = loop.time() + wait
    try:
        while await execs.running(api, made.id):
            if loop.time() >= until:
                break
            await asyncio.sleep(POLL)
        else:
            return GONE
        if not shell or not made.mark:
            return NO_SHELL
        if await _gone_within(api, made, "TERM", GRACE):
            return ENDED
        if await _gone_within(api, made, "KILL", KILL_WAIT):
            return KILLED
        return LEFT
    except Refused:
        # The container stopped meanwhile, which ends everything in it, or Docker refused the
        # script: Docker says which.
        try:
            return LEFT if await execs.running(api, made.id) else ENDED
        except (Refused, Missing, Unreachable):
            return LEFT
    except (Missing, Unreachable):
        return LEFT
