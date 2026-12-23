"""Windows' time zone names (`Eastern Standard Time`) and IANA's (`America/Toronto`), as Microsoft
Graph names an event's zone (docs/communication/accounts.md#microsoft-graph): read and written
through CLDR's `windowsZones` table, kept as data in `windows_zones.json`, Unicode's licence beside
it (`windows_zones.LICENSE`). `windows` is each Windows zone's IANA zone for no place in particular
(CLDR's `001`), and `iana` the Windows zone of every IANA zone CLDR places, links among them."""

from __future__ import annotations

import functools
import json
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

TABLE = Path(__file__).with_name("windows_zones.json")
UTC_NAMES = {"utc", "tzone://microsoft/utc", "etc/utc", "etc/gmt", "gmt", "z"}


@functools.cache
def _table() -> dict[str, dict[str, str]]:
    return json.loads(TABLE.read_text(encoding="utf-8"))


def to_iana(name: str | None) -> str | None:
    """The IANA zone for a zone as Graph names it: a Windows name, or an IANA one already. None
    for one JIG can't place (Outlook's own `tzone://Microsoft/Custom`), which is taken as UTC."""
    name = (name or "").strip()
    if not name:
        return None
    if name.lower() in UTC_NAMES:
        return "UTC"
    if found := _table()["windows"].get(name):
        return found
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return None
    return name


def to_windows(zone: str | None) -> str:
    """The Windows name of an IANA zone, for Graph; one CLDR doesn't place goes by its IANA name,
    which Graph takes too, and none (a floating time) or UTC as UTC."""
    zone = (zone or "").strip()
    if not zone or zone.lower() in UTC_NAMES:
        return "UTC"
    return _table()["iana"].get(zone, zone)
