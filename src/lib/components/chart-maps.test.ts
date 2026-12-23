/* Map charts' outlines and projections (./chart-maps.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { azimuthal, decodeTopology, equalEarth, mapsIn, withMaps, type Projection } from './chart-maps.ts';

test('TopoJSON is made GeoJSON: arcs summed, placed and joined, backwards where ~', () => {
	// Two squares sharing an edge: the shared arc once, the second square taking it backwards.
	const topology = {
		transform: { scale: [1, 1] as [number, number], translate: [10, 20] as [number, number] },
		arcs: [
			[[1, 0], [0, 1]],
			[[1, 1], [-1, 0], [0, -1], [1, 0]],
			[[1, 0], [1, 0], [0, 1], [-1, 0]]
		] as [number, number][][],
		objects: { regions: { geometries: [
			{ type: 'Polygon', arcs: [[0, 1]], properties: { name: 'West', code: 'W' } },
			{ type: 'MultiPolygon', arcs: [[[2, ~0]]], properties: { name: 'East', code: 'E' } }
		] } },
		centre: [11, 21] as [number, number]
	};
	const { geoJSON, centre, places } = decodeTopology(topology);
	assert.deepEqual([...places], ['West', 'East']);
	const [west, east] = geoJSON.features as { geometry: { coordinates: unknown } }[];
	assert.deepEqual(west.geometry.coordinates, [[[11, 20], [11, 21], [10, 21], [10, 20], [11, 20]]]);
	assert.deepEqual(east.geometry.coordinates, [[[[11, 20], [12, 20], [12, 21], [11, 21], [11, 20]]]]);
	assert.deepEqual(centre, [11, 21]);
});

const roundTrips = (projection: Projection, points: [number, number][]) => {
	for (const p of points) {
		const back = projection.unproject(projection.project(p));
		assert.ok(Math.abs(back[0] - p[0]) < 1e-6 && Math.abs(back[1] - p[1]) < 1e-6, `${p} came back as ${back}`);
	}
};

test('the projections go back to where they came from, north up the page', () => {
	roundTrips(equalEarth, [[0, 0], [-75.7, 45.4], [179, -60], [-120, 80]]);
	roundTrips(azimuthal([-97.8, 59]), [[-97.8, 59], [-75.7, 45.4], [-140, 69], [-52, 47]]);
	// y is down the page: north is less.
	assert.ok(equalEarth.project([0, 60])[1] < equalEarth.project([0, 0])[1]);
	assert.ok(azimuthal([0, 50]).project([0, 60])[1] < 0);
});

test('a shipped map is drawn in its projection, and places not on it are said', () => {
	const option = {
		geo: { map: 'world', projection: 'plain' },
		series: [{ type: 'map', map: 'CA', unplaced: ['A', 'B', 'C', 'D', 'E', 'F', 'G'], data: [] }, { type: 'map', map: 'mine' }]
	};
	assert.deepEqual(mapsIn(option), ['CA', 'world']);
	const loaded = new Map([['world', { centre: [0, 0] as [number, number], places: new Set(['Canada']) }], ['CA', { centre: [-97.8, 59] as [number, number], places: new Set(['Ontario']) }]]);
	const drawn = withMaps(option, loaded, { unplaced: (places) => `Not on the map: ${places.join(', ')}` });
	const [ca, mine] = drawn.series as Record<string, unknown>[];
	assert.equal(typeof (ca.projection as Projection).project, 'function');
	assert.equal(ca.unplaced, undefined);
	assert.equal(mine.projection, undefined);
	assert.equal((drawn.geo as Record<string, unknown>).projection, undefined);
	assert.deepEqual(drawn.title, [{ subtext: 'Not on the map: A, B, C, D, E, +2', left: 0, bottom: 0, itemGap: 0, padding: 0 }]);
	// A map not fetched yet is left as it is.
	assert.deepEqual(withMaps(option, new Map(), undefined).series, option.series);
	// The node's places counted past the hundred it names, and a fence's or a widget's found by
	// the map's own names.
	const words = { unplaced: (places: string[]) => places.join(', ') };
	const counted = withMaps({ series: [{ type: 'map', map: 'CA', unplaced: ['A', 'B', 'C', 'D', 'E', 'F'], unplacedCount: 500, data: [] }] }, loaded, words);
	assert.equal((counted.title as Record<string, unknown>[])[0].subtext, 'A, B, C, D, E, +495');
	assert.equal((counted.series as Record<string, unknown>[])[0].unplacedCount, undefined);
	const rows = { dataset: { source: [{ Country: 'Canada', n: 1 }, { Country: 'USA', n: 2 }] }, series: [{ type: 'map', map: 'world' }] };
	assert.equal((withMaps(rows, loaded, words).title as Record<string, unknown>[])[0].subtext, 'USA');
	assert.equal(withMaps({ ...rows, series: [{ type: 'map', map: 'world', nameMap: { USA: 'Canada' } }] }, loaded, words).title, undefined);
});

test('a map series reads its places from the dataset as data, by encode or the first columns', () => {
	const rows = [{ Country: 'Canada', Note: 'big', Visitors: 820 }, { Country: 'Japan', Note: 'far', Visitors: '150' }];
	const series = (option: Record<string, unknown>) => {
		const drawn = withMaps(option, new Map()).series;
		return (Array.isArray(drawn) ? drawn[0] : drawn) as Record<string, unknown>;
	};
	assert.deepEqual(series({ dataset: { source: rows }, series: [{ type: 'map', map: 'world' }] }).data, [{ name: 'Canada', value: 820 }, { name: 'Japan', value: 150 }]);
	const encoded = series({ dataset: [{ source: [] }, { source: rows }], series: [{ type: 'map', map: 'world', datasetIndex: 1, encode: { itemName: 'Note', value: 'Visitors' } }] });
	assert.deepEqual(encoded, { type: 'map', map: 'world', data: [{ name: 'big', value: 820 }, { name: 'far', value: 150 }] });
	const headed = series({ dataset: { source: [['Place', 'n'], ['Peru', 4]] }, series: { type: 'map', map: 'world' } });
	assert.deepEqual(headed.data, [{ name: 'Peru', value: 4 }]);
	// Its own data wins.
	assert.deepEqual(series({ dataset: { source: rows }, series: [{ type: 'map', map: 'world', data: [] }] }).data, []);
});

test('a shipped map fits its box whole, keeping its shape and the sides an option sets', () => {
	const loaded = new Map([['world', { centre: [0, 0] as [number, number], places: new Set<string>() }]]);
	const fit = (given: Record<string, unknown>) => {
		const { projection: _, ...rest } = (withMaps({ series: [{ type: 'map', map: 'world', ...given }] }, loaded).series as Record<string, unknown>[])[0];
		return rest;
	};
	// As the Chart node gives one: the sides added, so it's as wide as a tall box and no wider.
	assert.deepEqual(fit({ top: 8, bottom: 64 }), { preserveAspect: 'contain', type: 'map', map: 'world', top: 8, bottom: 64, left: 0, right: 0 });
	assert.deepEqual(fit({}), { preserveAspect: 'contain', type: 'map', map: 'world', left: 0, right: 0, top: 0, bottom: 0 });
	// One edge given (a title's room) gets the other; a size, a word or its own choice is kept.
	assert.deepEqual(fit({ top: 40 }), { preserveAspect: 'contain', type: 'map', map: 'world', top: 40, bottom: 0, left: 0, right: 0 });
	assert.deepEqual(fit({ top: '10px', left: '-5%' }), { preserveAspect: 'contain', type: 'map', map: 'world', top: '10px', left: '-5%', bottom: 0, right: 0 });
	// Placed by a word alone, it has the whole box that way, shrunk to fit and placed in it.
	assert.deepEqual(fit({ left: 'center' }), { preserveAspect: 'contain', type: 'map', map: 'world', left: 'center', width: '100%', top: 0, bottom: 0 });
	assert.deepEqual(fit({ top: 'middle' }), { preserveAspect: 'contain', type: 'map', map: 'world', top: 'middle', height: '100%', left: 0, right: 0 });
	assert.deepEqual(fit({ left: 'center', width: 300, height: 200, preserveAspect: false }), { preserveAspect: false, type: 'map', map: 'world', left: 'center', width: 300, height: 200 });
});

test('every shipped map decodes, its places named and coded once', () => {
	for (const name of ['world', 'CA', 'FR']) {
		const topology = JSON.parse(readFileSync(new URL(`../../../static/maps/${name}.json`, import.meta.url), 'utf8'));
		const features = decodeTopology(topology).geoJSON.features as { properties: { name: string; code: string } }[];
		assert.ok(features.length > 10);
		assert.equal(new Set(features.map((f) => f.properties.name)).size, features.length);
		assert.equal(new Set(features.map((f) => f.properties.code)).size, features.length);
	}
});
