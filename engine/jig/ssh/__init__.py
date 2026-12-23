"""SSH keys JIG keeps (docs/architecture/ssh-keys/README.md): `keys.py` key pairs made and read,
their public halves and fingerprints; `store.py` the keys kept in `ssh_keys.json`, their private
halves sealed with the account's data key; `hosts.py` known hosts' names, keys and lines,
`known_hosts.py` the hosts JIG trusts, and `scan.py` a host's keys fetched with ssh-keyscan;
`agent.py` JIG's own ssh-agent, lending the keys, and `lending.py` what Git is given to reach a host
over SSH; `nicknames.py` host nicknames, JIG's own SSH config and the programs given it;
`authorized.py` the fixed scripts that add a key to a host's authorized_keys and take it out."""

from .hosts import (
    PORT,
    HostKey,
    HostKeyChanged,
    InvalidHost,
    fingerprint_given,
    named,
    parse,
    target,
)
from .keys import MADE, MOST, InvalidKey, NeedsPassphrase, Pair, WrongPassphrase, line, make, read
from .known_hosts import KnownHosts
from .nicknames import HostNicknames, Nickname
from .scan import SCAN_TIMEOUT, ScanFailed, scan
from .store import FIELDS, ROTATED, SshKey, SshKeys

__all__ = [
    "FIELDS",
    "MADE",
    "MOST",
    "PORT",
    "ROTATED",
    "SCAN_TIMEOUT",
    "HostKey",
    "HostKeyChanged",
    "HostNicknames",
    "InvalidHost",
    "InvalidKey",
    "KnownHosts",
    "NeedsPassphrase",
    "Nickname",
    "Pair",
    "ScanFailed",
    "SshKey",
    "SshKeys",
    "WrongPassphrase",
    "fingerprint_given",
    "line",
    "make",
    "named",
    "parse",
    "read",
    "scan",
    "target",
]
