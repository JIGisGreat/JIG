"""Map charts (docs/graph/charts.md#maps): a region per row coloured by its value, on the world's
countries or a country's provinces and states, Natural Earth's outlines shipped with the window
(`static/maps/`, made by scripts/maps/build.py). The engine has only their names and codes
(`chart_regions.json.gz`), to find each row's region by any of them."""

import gzip
import json
import unicodedata
from functools import cache
from pathlib import Path

from ...operations.errors import Invalid
from .chart_columns import Columns, columns_of, number_columns, weight, weight_column
from .tables import _get

REGIONS = Path(__file__).with_name("chart_regions.json.gz")
WORLD = "world"
# How many of the names not on the map the option keeps, for the window to say; it says how
# many there are in all too (`unplacedCount`).
UNPLACED = 100


def normal(text: str) -> str:
    """A name as names are compared: no case, accents, spaces or marks, `&` as `and`."""
    text = unicodedata.normalize("NFKD", text.replace("&", " and ")).casefold()
    return "".join(c for c in text if c.isalnum())


@cache
def _index() -> dict[str, dict]:
    """Each map's name and regions: a region's code, then its name, then its other names and
    codes, most likely first."""
    return json.loads(gzip.decompress(REGIONS.read_bytes()))


@cache
def _lookup(map_code: str) -> dict[str, str]:
    """A map's regions by any of their names or codes, compared as `normal` makes them. A name
    two regions share is the one's whose it is sooner: a code or a name before another's
    alternative."""
    regions = _index()[map_code]["regions"]
    found: dict[str, str] = {}
    longest = max((len(names) for names in regions.values()), default=0)
    for at in range(longest):
        for code, names in regions.items():
            if at < len(names):
                found.setdefault(normal(names[at]), code)
    return found


def which_map(given: str) -> str:
    """The map a Map input names: the world's when it's empty, else a country's provinces and
    states, by the country's name or code."""
    key = normal(given)
    if not key or key in (WORLD, "theworld", "countries"):
        return WORLD
    code = _lookup(WORLD).get(key)
    if code is None or code not in _index():
        raise Invalid("There's no map of {map}", map=given.strip())
    return code


def region_map(rows: list, c: Columns, given: str) -> dict:
    """A map: a region per name or code in X (or the first column that isn't numbers), coloured
    by its rows' first column of Values summed, or how many rows name it."""
    code = which_map(given)
    numbers = number_columns(rows, set())
    places = c.x or next((k for k in columns_of(rows) if k not in numbers), "")
    if not places:
        raise Invalid("No column of places to use")
    column = weight_column(rows, c, {places})
    names, lookup = _index()[code]["regions"], _lookup(code)
    sums: dict[str, float] = {}
    missing: dict[str, None] = {}
    for r in rows:
        place, w = _get(r, places), weight(r, column)
        if place is None or place == "" or w is None:
            continue
        region = lookup.get(normal(str(place)))
        if region is None:
            missing[str(place)] = None
            continue
        sums[region] = sums.get(region, 0) + w
    if not sums and missing:
        raise Invalid(
            "None of {column}'s places are on the map of {map}, such as {place}",
            column=places,
            map=_index()[code]["name"],
            place=next(iter(missing)),
        )
    low, high = (min(sums.values()), max(sums.values())) if sums else (0, 1)
    option: dict = {
        "visualMap": {
            "min": low,
            "max": high if high > low else low + 1,
            "calculable": True,
            "orient": "horizontal",
            "right": 0,
            "bottom": 0,
        },
        "series": [
            {
                "name": column or places,
                "type": "map",
                "map": code,
                "top": 8,
                "bottom": 64,
                "selectedMode": False,
                "data": [{"name": names[k][0], "value": v} for k, v in sums.items()],
            }
        ],
    }
    if missing:
        # Said under the map by the window, in its language (`chart-maps.ts`).
        option["series"][0]["unplaced"] = list(missing)[:UNPLACED]
        option["series"][0]["unplacedCount"] = len(missing)
    return option
