/* Map charts' outlines (docs/graph/charts.md#maps): Natural Earth's countries (`world`) and each
   country's provinces and states (its code, `CA`), shipped as TopoJSON in `static/maps/` and
   made GeoJSON, as ECharts takes a map, when a chart first names one. Each is drawn in a
   projection, a world map in Equal Earth and a country's centred on it in Lambert's azimuthal
   equal-area, so neither is stretched toward the poles; an option names another as text, as
   functions don't survive cleaning. */

import { isObj, list, type Obj } from '#lib/utils/objects.ts';

type Point = [number, number];

/** The maps JIG ships, by the name an option gives `map`. */
export const isShippedMap = (name: unknown): name is string => typeof name === 'string' && /^(world|[A-Z]{2,3})$/.test(name);

/** The map series and geo components in an option. */
function mapParts(option: Obj): Obj[] {
	const series = list(option.series).filter((s): s is Obj => isObj(s) && s.type === 'map');
	return [...series, ...list(option.geo).filter(isObj)];
}

/** The shipped maps an option names. */
export function mapsIn(option: Obj): string[] {
	return [...new Set(mapParts(option).map((p) => p.map).filter(isShippedMap))];
}

interface Topology {
	transform: { scale: Point; translate: Point };
	arcs: Point[][];
	objects: { regions: { geometries: { type: string; arcs: number[][] | number[][][]; properties: Obj }[] } };
	centre?: Point;
}

/** A shipped map registered: the middle of its places, and their names, as ECharts matches a
    row's to one. */
export interface Shipped {
	centre: Point;
	places: Set<string>;
}

/** A shipped map, as ECharts registers one, with what's kept of it once it is. */
export interface ShippedMap extends Shipped {
	geoJSON: Obj;
}

/** TopoJSON as GeoJSON: each arc's points summed from the first and placed by the transform,
    a ring its arcs joined (~i the i-th backwards), each after the first without its first point. */
export function decodeTopology(topology: Topology): ShippedMap {
	const { scale, translate } = topology.transform;
	const arcs = topology.arcs.map((arc) => {
		let x = 0;
		let y = 0;
		return arc.map(([dx, dy]): Point => {
			x += dx;
			y += dy;
			return [x * scale[0] + translate[0], y * scale[1] + translate[1]];
		});
	});
	const ring = (indices: number[]): Point[] => {
		const points: Point[] = [];
		for (const i of indices) {
			const arc = i < 0 ? [...arcs[~i]].reverse() : arcs[i];
			points.push(...(points.length ? arc.slice(1) : arc));
		}
		return points;
	};
	const features = topology.objects.regions.geometries.map((g) => ({
		type: 'Feature',
		properties: g.properties,
		geometry:
			g.type === 'Polygon'
				? { type: 'Polygon', coordinates: (g.arcs as number[][]).map(ring) }
				: { type: 'MultiPolygon', coordinates: (g.arcs as number[][][]).map((p) => p.map(ring)) }
	}));
	const places = new Set(features.map((f) => String(f.properties.name ?? '')));
	return { geoJSON: { type: 'FeatureCollection', features }, centre: topology.centre ?? [0, 0], places };
}

const RAD = Math.PI / 180;

/** A projection as ECharts takes one, y down the page. */
export interface Projection {
	project: (p: Point) => Point;
	unproject: (p: Point) => Point;
}

// Equal Earth (Šavrič, Patterson and Jenny, 2018).
const [A1, A2, A3, A4] = [1.340264, -0.081106, 0.000893, 0.003796];
const M = Math.sqrt(3) / 2;
const eeY = (t: number) => t * (A1 + A2 * t * t + t ** 6 * (A3 + A4 * t * t));
const eeY1 = (t: number) => A1 + 3 * A2 * t * t + t ** 6 * (7 * A3 + 9 * A4 * t * t);

export const equalEarth: Projection = {
	project: ([lon, lat]) => {
		const t = Math.asin(M * Math.sin(lat * RAD));
		return [((lon * RAD * Math.cos(t)) / (M * eeY1(t))) / RAD, -eeY(t) / RAD];
	},
	unproject: ([x, y]) => {
		// θ found from y by Newton's method; it settles in a few steps.
		const target = -y * RAD;
		let t = target;
		for (let i = 0; i < 12; i++) {
			const step = (eeY(t) - target) / eeY1(t);
			t -= step;
			if (Math.abs(step) < 1e-12) break;
		}
		const lon = (M * x * RAD * eeY1(t)) / Math.cos(t);
		return [lon / RAD, Math.asin(Math.sin(t) / M) / RAD];
	}
};

/** Lambert's azimuthal equal-area projection, centred on `centre`. */
export function azimuthal([lon0, lat0]: Point): Projection {
	const [sin0, cos0] = [Math.sin(lat0 * RAD), Math.cos(lat0 * RAD)];
	return {
		project: ([lon, lat]) => {
			const [sin, cos] = [Math.sin(lat * RAD), Math.cos(lat * RAD)];
			const dl = (lon - lon0) * RAD;
			const k = Math.sqrt(2 / Math.max(1e-12, 1 + sin0 * sin + cos0 * cos * Math.cos(dl)));
			return [(k * cos * Math.sin(dl)) / RAD, -(k * (cos0 * sin - sin0 * cos * Math.cos(dl))) / RAD];
		},
		unproject: ([x, y]) => {
			const [px, py] = [x * RAD, -y * RAD];
			const rho = Math.hypot(px, py);
			if (rho < 1e-12) return [lon0, lat0];
			const c = 2 * Math.asin(Math.min(1, rho / 2));
			const lat = Math.asin(Math.cos(c) * sin0 + (py * Math.sin(c) * cos0) / rho);
			const lon = lon0 * RAD + Math.atan2(px * Math.sin(c), rho * cos0 * Math.cos(c) - py * sin0 * Math.sin(c));
			return [lon / RAD, lat / RAD];
		}
	};
}

/** The projection an option names (`'equal-earth'`, `'azimuthal'`, `'plain'` for none), or
    the map's own. */
function projectionFor(name: string, given: unknown, centre: Point): Projection | undefined {
	const named = typeof given === 'string' ? given : name === 'world' ? 'equal-earth' : 'azimuthal';
	if (named === 'plain') return undefined;
	return named === 'equal-earth' ? equalEarth : azimuthal(centre);
}

/** What a map chart says in the window's language. */
export interface MapWords {
	/** The places a row named that aren't on the map, filled with them in a list. */
	unplaced: (places: string[]) => string;
}

/** How many of the places not on the map are named; the rest are counted. */
const NAMED = 5;

/** A map series' places from the dataset it reads, as `data` (`{name, value}`): ECharts colours
    a place a dataset leaves out in the series' colour, where one `data` leaves out is muted as
    having no value. The name is `encode`'s `itemName`, else the first column of text; the value
    `encode`'s `value`, else the first of numbers. Rows are objects, or lists under a header. */
function fromDataset(option: Obj, series: Obj): Obj {
	if (series.data !== undefined) return series;
	const sets = list(option.dataset);
	const set = sets[typeof series.datasetIndex === 'number' ? series.datasetIndex : 0];
	if (!isObj(set) || !Array.isArray(set.source) || !set.source.length) return series;
	let rows = set.source as unknown[];
	let header: unknown[] | undefined;
	if (Array.isArray(rows[0]) && rows.length > 1 && (rows[0] as unknown[]).every((v) => typeof v === 'string')) {
		header = rows[0] as unknown[];
		rows = rows.slice(1);
	}
	const first = rows[0];
	const keys: (string | number)[] = Array.isArray(first) ? first.map((_, i) => i) : isObj(first) ? Object.keys(first) : [];
	const cell = (row: unknown, k: string | number): unknown => (Array.isArray(row) ? row[k as number] : isObj(row) ? row[k as string] : undefined);
	const named = (given: unknown, test: (v: unknown) => boolean) => {
		if (typeof given === 'number' || typeof given === 'string') {
			const at = header ? header.indexOf(given) : -1;
			return at >= 0 ? at : given;
		}
		return keys.find((k) => test(cell(first, k)));
	};
	const encode = isObj(series.encode) ? series.encode : {};
	const name = named(list(encode.itemName)[0], (v) => typeof v === 'string');
	const value = named(list(encode.value)[0], (v) => typeof v === 'number' || (typeof v === 'string' && v.trim() !== '' && Number.isFinite(Number(v))));
	if (name === undefined || value === undefined) return series;
	const { encode: _, datasetIndex: __, ...rest } = series;
	return { ...rest, data: rows.map((r) => ({ name: String(cell(r, name) ?? ''), value: Number(cell(r, value)) })) };
}

/** The places a map series names that a shipped map doesn't have: the Chart node's (`unplaced`,
    some of `unplacedCount`), and those of its data not among the map's places, unless its own
    `nameMap` or `nameProperty` matches them otherwise. */
function notOnMap(series: Obj, loaded: Map<string, Shipped>, out: { named: Set<string>; more: number }): void {
	const given = Array.isArray(series.unplaced) ? series.unplaced.map(String) : [];
	for (const name of given) out.named.add(name);
	if (typeof series.unplacedCount === 'number') out.more += Math.max(0, series.unplacedCount - given.length);
	const map = isShippedMap(series.map) ? loaded.get(series.map) : undefined;
	if (!map || series.nameMap !== undefined || series.nameProperty !== undefined || !Array.isArray(series.data)) return;
	for (const d of series.data) {
		const name = isObj(d) ? d.name : undefined;
		if (typeof name === 'string' && name && !map.places.has(name)) out.named.add(name);
	}
}

/** A map part fitted to its box whole, as wide or as high as it has room for and centred the
    other way: ECharts sizes a map from its top and bottom alone, so a world map in a tall,
    narrow box is cut off at the sides, and stretches it given all four, unless told to keep
    its shape (`preserveAspect`). A side the option sets is kept; a pair it sets none of is
    the box's edges. */
function fitted(p: unknown): unknown {
	if (!isObj(p)) return p;
	const out: Obj = { preserveAspect: 'contain', ...p };
	// A length, not a word, which places it by its size (`middle`).
	const edge = (v: unknown) => typeof v === 'number' || (typeof v === 'string' && /^-?[\d.]+(px|%)?$/.test(v));
	const word = (v: unknown) => v !== undefined && !edge(v);
	for (const [a, b, size] of [['left', 'right', 'width'], ['top', 'bottom', 'height']]) {
		if (p[size] !== undefined) continue;
		// Placed by a word alone, it's given the whole box to shrink in, or it's cut off.
		if ((word(p[a]) && p[b] === undefined) || (word(p[b]) && p[a] === undefined)) {
			out[size] = '100%';
			continue;
		}
		if (p[a] === undefined && (p[b] === undefined || edge(p[b]))) out[a] = 0;
		if (p[b] === undefined && (p[a] === undefined || edge(p[a]))) out[b] = 0;
	}
	return out;
}

/** `option` with each map series' places from its dataset, each shipped map drawn in its
    projection and fitted to its box, and the places not on it said under it. `loaded` has the
    maps registered. */
export function withMaps(given: Obj, loaded: Map<string, Shipped>, words?: MapWords): Obj {
	const parts = mapParts(given);
	if (!parts.length) return given;
	const projected = (p: unknown): unknown => {
		if (!isObj(p) || !isShippedMap(p.map) || !loaded.has(p.map)) return p;
		const { projection, unplaced: _, unplacedCount: __, ...rest } = p;
		const chosen = projectionFor(p.map, projection, (loaded.get(p.map) as Shipped).centre);
		return fitted(chosen ? { ...rest, projection: chosen } : rest);
	};
	const option: Obj = { ...given };
	const missing = { named: new Set<string>(), more: 0 };
	const drawn = (s: Obj) => {
		const read = fromDataset(given, s);
		notOnMap(read, loaded, missing);
		return projected(read);
	};
	if (Array.isArray(option.series)) option.series = option.series.map((s) => (isObj(s) && s.type === 'map' ? drawn(s) : s));
	else if (isObj(option.series) && option.series.type === 'map') option.series = drawn(option.series);
	if (Array.isArray(option.geo)) option.geo = option.geo.map(projected);
	else if (option.geo !== undefined) option.geo = projected(option.geo);
	const unplaced = [...missing.named];
	const rest = Math.max(0, unplaced.length - NAMED) + missing.more;
	if (unplaced.length && words) {
		const shown = rest ? [...unplaced.slice(0, NAMED), `+${rest}`] : unplaced;
		option.title = [...list(option.title), { subtext: words.unplaced(shown), left: 0, bottom: 0, itemGap: 0, padding: 0 }];
	}
	return option;
}

/** The shipped maps registered, with their middles. */
export const shipped = new Map<string, Shipped>();
const loading = new Map<string, Promise<void>>();

/** The shipped maps named that aren't registered yet, fetched and registered; one that can't
    be is left for ECharts to say so. */
export function loadMaps(names: string[], register: (name: string, geoJSON: Obj) => void): Promise<void> | undefined {
	const missing = names.filter((n) => !shipped.has(n));
	if (!missing.length) return undefined;
	return Promise.all(
		missing.map((name) => {
			let pending: Promise<void> | undefined = loading.get(name);
			if (!pending) {
				pending = fetch(`/maps/${name}.json`)
					.then((r) => (r.ok ? (r.json() as Promise<Topology>) : Promise.reject(new Error(r.statusText))))
					.then((topology) => {
						const { geoJSON, centre, places } = decodeTopology(topology);
						register(name, geoJSON);
						shipped.set(name, { centre, places });
					})
					.catch(() => {
						loading.delete(name);
					});
				loading.set(name, pending);
			}
			return pending;
		})
	).then(() => undefined);
}
