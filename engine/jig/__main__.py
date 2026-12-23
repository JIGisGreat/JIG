"""``jig`` command: run the engine (and, if built, the editor) on one port.

``jig paths`` prints where settings, workflows and caches are kept. ``jig reset-password`` sets a
new password for the account (docs/architecture/sign-in/account.md#recovery)."""

from __future__ import annotations

import argparse
import getpass
import ipaddress
import logging
import os

import uvicorn

log = logging.getLogger("jig")

DEFAULT_PORT = 8730
# Where `npm run dev` serves the editor.
DEV_EDITOR = "http://localhost:5173"


def _is_loopback(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def main() -> None:
    parser = argparse.ArgumentParser(prog="jig", description="Run the JIG engine.")
    parser.add_argument(
        "command",
        nargs="?",
        choices=["serve", "paths", "reset-password"],
        default="serve",
        help="serve (default); paths: print where JIG keeps its files; reset-password: a new "
        "password for the account",
    )
    parser.add_argument(
        "--host",
        default=os.environ.get("JIG_HOST", "127.0.0.1"),
        help="address to listen on (env JIG_HOST)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("JIG_PORT", DEFAULT_PORT)),
        help="port (env JIG_PORT)",
    )
    parser.add_argument("--reload", action="store_true", help="reload on code changes (dev)")
    parser.add_argument(
        "--authenticator",
        action="store_true",
        help="reset-password: also remove the authenticator, set up again at the next sign-in",
    )
    args = parser.parse_args()

    if args.command == "paths":
        from .paths import resolve_paths

        for name, path in resolve_paths().describe().items():
            print(f"{name:<10} {path}")
        return
    if args.command == "reset-password":
        raise SystemExit(reset_password(args.authenticator))

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    # The app reads where it listens from here (the Terminal is off elsewhere,
    # docs/editors/terminal.md#security); with --reload it runs in a child process.
    os.environ["JIG_HOST"] = args.host
    # And the port, where Render Layout opens the print page (app.print_address).
    os.environ["JIG_PORT"] = str(args.port)
    # Developing: the editor comes from the Vite dev server, never from a `build/` that has
    # gone stale (docs/architecture/deployment/running.md#deployment).
    # And nothing removes the developer's home folder (files.protecting_home).
    if args.reload:
        os.environ.setdefault("JIG_DEV_EDITOR", DEV_EDITOR)
        os.environ.setdefault("JIG_PROTECT_HOME", "1")
    if not _is_loopback(args.host):
        from .account.gate import turned_on
        from .containers import containers_allowed
        from .process import terminal_allowed

        terminal, _ = terminal_allowed(os.environ)
        containers, _ = containers_allowed(os.environ)
        log.warning(
            "%s", listening_warning(args.host, not turned_on(os.environ), terminal, containers)
        )

    uvicorn.run(
        "jig.app:create_app",
        factory=True,
        host=args.host,
        port=args.port,
        reload=args.reload,
        # The app believes proxies' headers itself, from JIG_TRUSTED_PROXIES (access.proxied).
        proxy_headers=False,
        # A line per request only while developing: otherwise they bury the setup code and the
        # warnings (docs/architecture/logging.md#log-files).
        access_log=args.reload,
    )


def listening_warning(host: str, signed_out: bool, terminal: bool, containers: bool) -> str:
    """What the log says at start when the engine listens beyond this machine: who can reach it,
    what they can do, and that a browser elsewhere reaching it over plain HTTP sends everything
    unencrypted (docs/architecture/safeguards/automated-attacks.md#https), in one warning, as a
    container's start reads it too."""
    from .access import https_warning

    return " ".join(
        (
            f"Listening on {host}.",
            "Sign-in is off (JIG_AUTHENTICATION=0): anyone who can reach this address can run "
            "workflows on this machine. (In a container this is expected: publish the port on "
            "127.0.0.1 only, as compose.yaml does.)"
            if signed_out
            else "Everyone who reaches it signs in.",
            "JIG_TERMINAL is set, so the Terminal is on: they can open a shell too."
            if terminal
            else "The Terminal is off; JIG_TERMINAL=1 turns it on.",
            "JIG_CONTAINERS is set, so containers are on: they can run containers as root on "
            "this machine."
            if containers
            else "Containers are off; JIG_CONTAINERS=1 turns them on.",
            f"It answers to localhost{'' if host in ('0.0.0.0', '::') else f' and {host}'}; add "
            "other names it's reached by to JIG_ALLOWED_HOSTS.",
            https_warning(host) or "",
        )
    ).strip()


def reset_password(authenticator: bool) -> int:
    """A new password, asked for here; with the recovery key the secrets are kept."""
    from .account import AccountError
    from .account import reset_password as reset
    from .paths import resolve_paths

    paths = resolve_paths()
    print("A new password for JIG's account.")
    print("The recovery key keeps the secrets JIG has sealed; leave it empty if it's lost.")
    try:
        key = getpass.getpass("Recovery key (or empty): ")
        password = getpass.getpass("New password: ")
        if getpass.getpass("New password again: ") != password:
            print("The passwords aren't the same: nothing was changed.")
            return 1
        done = reset(
            paths.account,
            password,
            key,
            authenticator,
            paths.settings,
            paths.sessions,
            paths.projects,
        )
    except AccountError as e:
        print(f"{e}: nothing was changed.")
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\nNothing was changed.")
        return 1
    print("The password is changed. Every browser signed in must sign in again.")
    if done.kept:
        print("The secrets are kept.")
    else:
        print("Without the recovery key, the secrets sealed before can't be opened.")
        if done.removed:
            print("They're removed, to enter again in Preferences › Environment, a project's")
            print("with the project chosen:")
            for name in done.removed:
                print(f"  {name}")
        print(f"The new recovery key, to keep somewhere safe: {done.recovery_key}")
        if os.environ.get("JIG_KEY_FILE", "").strip():
            print("Put it in the key file (JIG_KEY_FILE) too, or the secrets stay locked at start.")
    if authenticator:
        print("The authenticator is removed: the next sign-in sets one up, with the code in")
        print("JIG's log.")
    return 0


if __name__ == "__main__":
    main()
