"""Connections (docs/ai/models/connections.md): the services JIG reaches models through, each a
kind of provider with a name, an address and the environment variable that holds its key.

They're saved in `settings.json` under `connections`, beside the environment variables set in
Preferences. JIG's own runtime is a connection too, `jig`, always the first and never saved,
changed or removed, and on a first start it's the only one but for each kind whose variable is
set (`found_by`: `OLLAMA_HOST`, a service's key), so no service is assumed. An install from
before E96 had one Ollama connection until the list was first changed, and keeps it (`EARLIER`).
A connection's id is what a model value names it by (`ollama:qwen3:8b`), so it's made once from
its first name and kept through renames.

The default model of each kind (docs/ai/models/connections.md#the-model-value) is saved beside them,
under `default_models`, as model values."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

from ..messages import Said
from ..settings import Settings, is_loopback, ollama_url
from ..storage import read_json, write_json
from ..types import DEFAULT_KINDS
from .anthropic import Anthropic
from .base import Provider
from .google import Google
from .jig import Jig
from .ollama import Ollama
from .openai import OpenAI

if TYPE_CHECKING:
    from ..runtimes import Runtime
    from ..runtimes.pytorch import PyTorch
    from .demand import Demand

# Every kind, by id, in the order Preferences offers them.
KINDS: dict[str, type[Provider]] = {p.kind: p for p in (Jig, Ollama, OpenAI, Anthropic, Google)}

VARIABLE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class InvalidConnection(Said, ValueError):
    pass


@dataclass(frozen=True)
class Connection:
    id: str
    name: str
    kind: str
    # Empty for the kind's own address (`Provider.default_url`).
    url: str = ""
    # The environment variable holding its key; empty for none.
    key: str = ""
    # Whether its models run on this machine, for what fits its GPU; None to tell from the
    # address (docs/editors/agents.md#sidebar-n).
    local: bool | None = None

    def address(self, settings: Settings) -> str:
        url = self.url or KINDS[self.kind].default_url(settings)
        return ollama_url(url) if self.kind == "ollama" else url.rstrip("/")

    def is_local(self, settings: Settings) -> bool:
        if self.kind == "jig":
            return True
        if self.local is not None:
            return self.local
        if self.kind == "ollama" and not self.url:
            return settings.ollama_local  # JIG_OLLAMA_LOCAL, or OLLAMA_HOST's own machine
        return is_loopback(urlsplit(self.address(settings)).hostname or "")

    def provider(
        self,
        settings: Settings,
        environ: Mapping[str, str],
        runtime: Runtime | None = None,
        demand: Demand | None = None,
        images: PyTorch | None = None,
    ) -> Provider:
        """Its adapter; JIG's own is given the runtimes, llama.cpp and PyTorch (`images`). One
        that loads models on this machine is given `demand`, to share its GPU
        (docs/ai/models/runtime.md#loading-by-demand)."""
        if self.kind == "jig":
            p: Provider = Jig(self.name, "", None, runtime, images)
        else:
            key = environ.get(self.key) if self.key else None
            p = KINDS[self.kind](self.name, self.address(settings), key)
        p.connection = self.id
        if demand is not None and p.manages and self.is_local(settings):
            p.demand = demand
            p.keep = settings.keep_loaded
        return p

    def describe(self, settings: Settings, environ: Mapping[str, str]) -> dict[str, Any]:
        """As Preferences and List Connections show it: what's saved, the address and machine
        it comes to, and whether its key's variable has a value (never the value)."""
        return {
            **asdict(self),
            "label": KINDS[self.kind].label,
            "address": self.address(settings),
            "on_this_machine": self.is_local(settings),
            "key_set": bool(self.key and environ.get(self.key)),
        }


JIG = Connection("jig", "JIG", "jig")
# What an install from before E96 had until its list was first changed: Ollama at OLLAMA_HOST.
EARLIER = (Connection("ollama", "Ollama", "ollama"),)

# What the config folder holds once an install has been used: an account, a window's layout.
USED = ("account.json", "layout.json")

# What `change` takes.
FIELDS = ("name", "url", "key", "local")


def slug(name: str) -> str:
    """An id from a name: lower case, words joined by hyphens, never a colon."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "connection"


class Connections:
    def __init__(
        self,
        settings_file: Path,
        environ: Mapping[str, str] | None = None,
        earlier: bool | None = None,
    ):
        """`environ` is read for the kinds found on a first start; `earlier` says the install
        was used before E96, so a list never changed is its one Ollama connection: unless
        given, when the config folder beside `settings.json` has an account or a layout."""
        self.file = settings_file
        self.environ: Mapping[str, str] = environ if environ is not None else {}
        if earlier is None:
            earlier = any((settings_file.parent / f).exists() for f in USED)
        self.earlier = earlier
        self.items: list[Connection] = []
        # The default model value of each kind that has one.
        self.defaults: dict[str, str] = {}
        self.load()

    def found(self) -> list[Connection]:
        """A first start's connections: one for each kind whose variable is set, named for it."""
        made: list[Connection] = []
        for p in KINDS.values():
            variable = p.found_by or p.key_variable
            if p.addable and variable and self.environ.get(variable, "").strip():
                name = p.named or p.label
                made.append(Connection(slug(name), name, p.kind, key=p.key_variable))
        return made

    def load(self) -> None:
        data = read_json(self.file)
        defaults = data.get("default_models")
        self.defaults = {
            k: v
            for k, v in (defaults if isinstance(defaults, dict) else {}).items()
            if k in DEFAULT_KINDS and isinstance(v, str) and v.strip()
        }
        stored = data.get("connections")
        if not isinstance(stored, list):
            # Settled once, and saved, so a variable changed later doesn't change the list.
            self.items = [JIG, *(EARLIER if self.earlier else self.found())]
            self._save()
            return
        self.items = [JIG]
        for c in stored:
            try:
                made = self._valid(Connection(**c))
            except (TypeError, InvalidConnection):
                continue  # one written by a later JIG, or by hand: left out, not fatal
            if made.kind != "jig":
                self.items.append(made)

    def _save(self) -> None:
        data = read_json(self.file)
        data["connections"] = [asdict(c) for c in self.items if c.kind != "jig"]
        write_json(self.file, data)

    def reset(self) -> None:
        """Back to a first start's connections and no default models."""
        data = read_json(self.file)
        data.pop("connections", None)
        data.pop("default_models", None)
        write_json(self.file, data)
        self.earlier = False
        self.load()

    def set_default(self, kind: str, value: str) -> None:
        """Make `value` the default model of `kind`; empty for none."""
        if kind not in DEFAULT_KINDS:
            raise ValueError(
                f"there's no kind of model {kind!r}: they're {', '.join(DEFAULT_KINDS)}"
            )
        if value.strip():
            self.defaults[kind] = value.strip()
        else:
            self.defaults.pop(kind, None)
        data = read_json(self.file)
        data["default_models"] = self.defaults
        write_json(self.file, data)

    def get(self, id: str) -> Connection:
        found = next((c for c in self.items if c.id == id), None)
        if found is None:
            raise LookupError(f"There's no connection {id!r}")
        return found

    def first(self, kind: str) -> Connection | None:
        return next((c for c in self.items if c.kind == kind), None)

    @staticmethod
    def _valid(c: Connection) -> Connection:
        if c.kind not in KINDS:
            raise InvalidConnection("unknown kind of connection {kind}", kind=repr(c.kind))
        if not c.name.strip():
            raise InvalidConnection("give the connection a name")
        if c.url and not urlsplit(c.url).scheme and c.kind != "ollama":
            raise InvalidConnection("the address is a URL, such as https://api.example.com/v1")
        if c.key and not VARIABLE.match(c.key):
            raise InvalidConnection(
                "the key is the name of an environment variable: letters, digits and "
                "underscores, not starting with a digit"
            )
        if c.local is not None and not isinstance(c.local, bool):
            raise InvalidConnection("on this machine is true, false or null")
        return replace(c, name=c.name.strip(), url=c.url.strip(), key=c.key.strip())

    def add(
        self,
        kind: str,
        name: str = "",
        url: str = "",
        key: str | None = None,
        local: bool | None = None,
    ) -> Connection:
        """A new connection. Without a name it's named for its kind (OpenAI for an
        OpenAI-compatible one); without a key's variable, its kind's usual one
        (ANTHROPIC_API_KEY)."""
        if kind not in KINDS:
            raise InvalidConnection("unknown kind of connection {kind}", kind=repr(kind))
        provider = KINDS[kind]
        if not provider.addable:
            raise InvalidConnection(
                "there's one {label} connection, and it's always there", label=provider.label
            )
        name = name.strip() or provider.named or provider.label
        taken = {c.id for c in self.items}
        base = slug(name)
        id, n = base, 2
        while id in taken:
            id, n = f"{base}-{n}", n + 1
        made = self._valid(
            Connection(id, name, kind, url, provider.key_variable if key is None else key, local)
        )
        self.items.append(made)
        self._save()
        return made

    def change(self, id: str, changes: Mapping[str, Any]) -> Connection:
        """Set fields of a connection: `name`, `url`, `key` and `local`. Its id and kind stay."""
        wrong = sorted(set(changes) - set(FIELDS))
        if wrong:
            raise InvalidConnection(
                "a connection has no field {wrong}: it has {fields}",
                wrong=repr(wrong[0]),
                fields=", ".join(FIELDS),
            )
        was = self._own(id)
        fields = {k: ("" if v is None and k != "local" else v) for k, v in changes.items()}
        for k in ("name", "url", "key"):
            if k in fields and not isinstance(fields[k], str):
                raise InvalidConnection("{field} is text", field=k)
        now = self._valid(replace(was, **fields))
        self.items = [now if c.id == id else c for c in self.items]
        self._save()
        return now

    def _own(self, id: str) -> Connection:
        """A connection the user may change or remove: any but JIG's."""
        found = self.get(id)
        if found.kind == "jig":
            raise InvalidConnection("JIG's own connection is always there, as it is")
        return found

    def remove(self, id: str) -> Connection:
        gone = self._own(id)
        self.items = [c for c in self.items if c.id != id]
        self._save()
        return gone
