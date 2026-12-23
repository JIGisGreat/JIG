"""Map charts' outlines from Natural Earth (docs/graph/charts.md#maps): the world's countries, and
each country's provinces and states, simplified and written as TopoJSON for the window
(`static/maps/`), with the names and codes the Chart node matches rows by for the engine
(`engine/jig/nodes/data/chart_regions.json.gz`). Run by hand when Natural Earth changes:

    python3 -I scripts/maps/build.py <folder with the two GeoJSON files>

See scripts/maps/README.md for which files and why."""

import gzip
import json
import math
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WINDOW = ROOT / "static" / "maps"
ENGINE = ROOT / "engine" / "jig" / "nodes" / "data" / "chart_regions.json.gz"
COUNTRIES = "ne_50m_admin_0_countries.geojson"
PROVINCES = "ne_10m_admin_1_states_provinces.geojson"

# How far a simplified line may stray, in degrees: the world's, and a country's as a share of
# its size (`span`), so every map is about as detailed at the size it's drawn.
WORLD_TOLERANCE = 0.04
SHARE = 1 / 600
LEAST = 0.002
# How far from a country's middle a place may be, as a share of its size, and be on its map.
FAR = 4
# ...and never one nearer than this, in degrees (about 1,100 km), so islands stay with their
# archipelago.
LEAST_AWAY = 10

# Antarctica, left off the world map: in any projection that keeps areas it's a band along the
# bottom as wide as the world, and a map's values are almost never about it.
LEFT_OUT = {"ATA"}

Point = tuple[float, float]


def normal(text: str) -> str:
    """A name as the engine compares them (`chart_maps.normal`): no case, accents or marks."""
    text = unicodedata.normalize("NFKD", text.replace("&", " and ")).casefold()
    return "".join(c for c in text if c.isalnum())


def rings_of(geometry: dict) -> list[list[list[Point]]]:
    """A geometry's polygons, each its rings, each without the point that closes it."""
    polygons = (
        geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
    )
    out = []
    for polygon in polygons:
        rings = []
        for ring in polygon:
            points: list[Point] = []
            for x, y in ring:
                p = (round(x, 6), round(y, 6))
                if not points or points[-1] != p:
                    points.append(p)
            if len(points) > 1 and points[0] == points[-1]:
                points.pop()
            if len(points) >= 3:
                rings.append(points)
        if rings:
            out.append(rings)
    return out


def simplified(line: list[Point], tolerance: float) -> list[Point]:
    """Douglas and Peucker's simplification, its ends kept, without recursion."""
    if len(line) < 3:
        return line
    keep = [False] * len(line)
    keep[0] = keep[-1] = True
    stack = [(0, len(line) - 1)]
    while stack:
        a, b = stack.pop()
        (ax, ay), (bx, by) = line[a], line[b]
        dx, dy = bx - ax, by - ay
        length = math.hypot(dx, dy)
        far, at = -1.0, -1
        for i in range(a + 1, b):
            px, py = line[i]
            if length:
                d = abs(dy * (px - ax) - dx * (py - ay)) / length
            else:
                d = math.hypot(px - ax, py - ay)
            if d > far:
                far, at = d, i
        if far > tolerance:
            keep[at] = True
            stack += [(a, at), (at, b)]
    return [p for p, k in zip(line, keep, strict=True) if k]


def area(ring: list[Point]) -> float:
    pairs = zip(ring, ring[1:] + ring[:1], strict=True)
    return abs(sum(ax * by - bx * ay for (ax, ay), (bx, by) in pairs)) / 2


class Topology:
    """Rings cut into arcs where neighbours meet, so a border shared by two regions is
    simplified once and drawn the same for both, as TopoJSON keeps it."""

    def __init__(self, features: list[tuple[dict, list]], tolerance: float):
        self.tolerance = tolerance
        self.arcs: list[list[Point]] = []
        self.known: dict[tuple, int] = {}
        near: dict[Point, set[Point]] = {}
        for _, polygons in features:
            for rings in polygons:
                for ring in rings:
                    for i, p in enumerate(ring):
                        near.setdefault(p, set()).update((ring[i - 1], ring[(i + 1) % len(ring)]))
        self.junctions = {p for p, n in near.items() if len(n) > 2}
        self.geometries = [self.geometry(props, polygons) for props, polygons in features]

    def arc(self, line: list[Point]) -> int:
        """The arc's index, ~index when it's an arc already met the other way round."""
        key, back = tuple(line), tuple(reversed(line))
        if key in self.known:
            return self.known[key]
        if back in self.known:
            return ~self.known[back]
        self.known[key] = len(self.arcs)
        self.arcs.append(simplified(line, self.tolerance))
        return self.known[key]

    def ring(self, ring: list[Point]) -> tuple[list[int], list[Point]]:
        """A ring as arcs, and its simplified points."""
        cuts = [i for i, p in enumerate(ring) if p in self.junctions]
        if not cuts:
            # A ring that meets no other starts at its least point, so an enclave's outline and
            # the hole it makes in its neighbour start alike, and is cut at its farthest point.
            start = ring.index(min(ring))
            ring = ring[start:] + ring[:start]
            sx, sy = ring[0]
            far = max(
                range(len(ring)), key=lambda i: (ring[i][0] - sx) ** 2 + (ring[i][1] - sy) ** 2
            )
            cuts = [0, far] if far else [0]
        else:
            ring = ring[cuts[0] :] + ring[: cuts[0]]
            cuts = [c - cuts[0] if c >= cuts[0] else c + len(ring) - cuts[0] for c in cuts]
        ends = [*cuts, len(ring)]
        closed = ring + ring[:1]
        indices, points = [], []
        for a, b in zip(ends, ends[1:], strict=False):
            index = self.arc(closed[a : b + 1])
            line = self.arcs[~index][::-1] if index < 0 else self.arcs[index]
            indices.append(index)
            points += line[:-1]
        return indices, points

    def geometry(self, props: dict, polygons: list) -> dict:
        kept = []
        for rings in polygons:
            arcs = []
            for n, ring in enumerate(rings):
                indices, points = self.ring(ring)
                if len(set(points)) >= 3 and area(points) > self.tolerance**2 / 4:
                    arcs.append(indices)
                elif n == 0:
                    break
            if arcs:
                kept.append(arcs)
        if not kept:
            # Too small to draw at this size: its biggest piece kept, simplified less.
            biggest = max((rings[0] for rings in polygons), key=area)
            line = simplified(biggest + biggest[:1], self.tolerance / 50)
            self.arcs.append(line)
            kept = [[[len(self.arcs) - 1]]]
        if len(kept) == 1:
            return {"type": "Polygon", "arcs": kept[0], "properties": props}
        return {"type": "MultiPolygon", "arcs": kept, "properties": props}

    def json(self, extra: dict) -> dict:
        """TopoJSON, its arcs on a grid a quarter of the tolerance apart, each point from the
        last."""
        xs = [x for arc in self.arcs for x, _ in arc]
        ys = [y for arc in self.arcs for _, y in arc]
        step = self.tolerance / 4
        x0, y0 = min(xs), min(ys)
        arcs = []
        for arc in self.arcs:
            out, last = [], (0, 0)
            for x, y in arc:
                q = (round((x - x0) / step), round((y - y0) / step))
                if out and q == last:
                    continue
                out.append([q[0] - last[0], q[1] - last[1]])
                last = q
            arcs.append(out if len(out) > 1 else [*out, [0, 0]])
        return {
            "type": "Topology",
            **extra,
            "transform": {"scale": [step, step], "translate": [round(x0, 6), round(y0, 6)]},
            "objects": {"regions": {"type": "GeometryCollection", "geometries": self.geometries}},
            "arcs": arcs,
        }


def span(polygons: list) -> tuple[Point, float]:
    """The middle of a map's places, weighted by their areas, and how big they are, the square
    root of their area, in degrees at the equator. Longitudes are taken east from the widest gap
    between them, so a country across 180° (Russia, Fiji) isn't the world."""
    lons = sorted({x for rings in polygons for ring in rings for x, _ in ring})
    gaps = [(b - a, b) for a, b in zip(lons, lons[1:], strict=False)]
    gaps.append((lons[0] + 360 - lons[-1], lons[0]))
    west = max(gaps)[1]
    total = cx = cy = 0.0
    for rings in polygons:
        ring = [((x - west) % 360, y) for x, y in rings[0]]
        lat = sum(y for _, y in ring) / len(ring)
        size = area(ring) * math.cos(math.radians(lat))
        total += size
        cx += size * sum(x for x, _ in ring) / len(ring)
        cy += size * lat
    middle = (cx / total + west + 180) % 360 - 180
    return (round(middle, 3), round(cy / total, 3)), math.sqrt(total)


def degrees(a: Point, b: Point) -> float:
    """How far apart two places are, in degrees of a great circle."""
    (lon1, lat1), (lon2, lat2) = (map(math.radians, p) for p in (a, b))
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return math.degrees(2 * math.asin(min(1, math.sqrt(h))))


def unique(name: str, code: str, seen: set[str]) -> str:
    out = name if name not in seen else f"{name} ({code})"
    seen.add(out)
    return out


def aliases(props: dict, fields: list[str], also: list[str]) -> list[str]:
    """A region's names and codes, each once, most likely first."""
    out: list[str] = []
    for value in [*also, *(props.get(f) for f in fields)]:
        for one in (value if isinstance(value, str) else "").split("|"):
            if one and one != "-99" and normal(one) and normal(one) not in map(normal, out):
                out.append(one)
    return out


def main(source: Path) -> None:
    countries = json.loads((source / COUNTRIES).read_text())["features"]
    provinces = json.loads((source / PROVINCES).read_text())["features"]
    languages = [k for k in countries[0]["properties"] if k.startswith("NAME_") and len(k) <= 8]
    index: dict[str, dict] = {}
    world, seen, codes = [], set(), {}
    for f in countries:
        p = f["properties"]
        a3 = p["ADM0_A3"]
        if a3 in LEFT_OUT:
            continue
        if p["ISO_A2"] != "-99":
            code = p["ISO_A2"]
        elif p["ISO_A2_EH"] != "-99" and p["ISO_A3_EH"] == a3:
            code = p["ISO_A2_EH"]
        else:
            code = a3
        assert code not in codes.values(), code
        codes[a3] = code
        name = unique(p["NAME"], code, seen)
        names = aliases(
            p,
            [
                "NAME_LONG",
                "ADMIN",
                "FORMAL_EN",
                "FORMAL_FR",
                "NAME_ALT",
                "NAME_SORT",
                "NAME_CIAWF",
                "BRK_NAME",
                *languages,
            ],
            [code, name, p["ISO_A3_EH"], a3],
        )
        world.append(({"name": name, "code": code}, rings_of(f["geometry"]), names))
    index["world"] = {
        "name": "World",
        "regions": {g[0]["code"]: [g[0]["name"], *g[2]] for g in world},
    }
    WINDOW.mkdir(parents=True, exist_ok=True)
    for old in WINDOW.glob("*.json"):
        old.unlink()
    topology = Topology([(p, g) for p, g, _ in world], WORLD_TOLERANCE)
    write(WINDOW / "world.json", topology.json({"centre": [0, 0]}))

    by_country: dict[str, list] = {}
    for f in provinces:
        p = f["properties"]
        if p["adm0_a3"] in codes:
            by_country.setdefault(p["adm0_a3"], []).append(f)
    province_languages = [
        k
        for k in provinces[0]["properties"]
        if k.startswith("name_") and len(k) <= 8 and k not in ("name_alt", "name_len")
    ]
    for a3, features in sorted(by_country.items()):
        code = codes[a3]
        regions, seen, region_codes = [], set(), set()
        for f in features:
            p = f["properties"]
            iso = p["iso_3166_2"] or ""
            region_code = (
                iso
                if iso and "-99" not in iso and "~" not in iso and iso not in region_codes
                else p["adm1_code"]
            )
            region_codes.add(region_code)
            name = unique(p["name"] or p["name_en"] or region_code, region_code, seen)
            short = (
                region_code.split("-", 1)[1]
                if "-" in region_code and region_code.startswith(code)
                else ""
            )
            postal = p["postal"] if p["postal"] and len(p["postal"]) >= 2 else ""
            names = aliases(
                p,
                ["name_en", "name_local", "name_alt", "gn_name", "woe_name", *province_languages],
                [region_code, name, short, postal],
            )
            regions.append(({"name": name, "code": region_code}, rings_of(f["geometry"]), names))
        centre, size = span([rings for _, g, _ in regions for rings in g])
        # Places far from the rest (France's overseas regions, Easter Island) would make the map
        # of the rest too small to read, so they're left off it, and said not to be on it.
        away = [r for r in regions if degrees(span(r[1])[0], centre) > max(FAR * size, LEAST_AWAY)]
        if away and len(away) < len(regions):
            print(code, "leaves out", ", ".join(r[0]["name"] for r in away))
            regions = [r for r in regions if r not in away]
            centre, size = span([rings for _, g, _ in regions for rings in g])
        topology = Topology([(p, g) for p, g, _ in regions], max(LEAST, size * SHARE))
        write(WINDOW / f"{code}.json", topology.json({"centre": list(centre)}))
        country = next(g for g in world if g[0]["code"] == code)[0]["name"]
        index[code] = {
            "name": country,
            "regions": {r[0]["code"]: [r[0]["name"], *r[2]] for r in regions},
        }
    ENGINE.write_bytes(
        gzip.compress(
            json.dumps(index, ensure_ascii=False, separators=(",", ":")).encode(), mtime=0
        )
    )
    total = sum(f.stat().st_size for f in WINDOW.glob("*.json"))
    size = ENGINE.stat().st_size / 1e6
    print(f"{len(index) - 1} countries, {total / 1e6:.1f} MB of outlines, index {size:.2f} MB")


def write(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
