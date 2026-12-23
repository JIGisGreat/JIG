/* Textures on geometry (docs/graph/fields.md#textures-on-geometry): a MaterialX pattern worked
   out on a sphere's corners by Store Named Attribute, and the same pattern drawn by Material
   Preview's material at each of them (`material-points.ts`), the two the same. */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';
import type { Sampled } from './material-points.ts';

type Values = Record<string, unknown>;

/** A UV Sphere, its UV map stored, `pattern`'s colour stored as `expected` on its corners and
    drawn by an unlit material Set Material gives it. */
function workflow(type: string, values: Values, output: string, dataType?: string) {
	const pattern = { id: 'p', type, values, ...(dataType ? { properties: { data_type: dataType } } : {}) };
	const store = (id: string, name: string, kind: string) => ({ id, type: 'geometry.store_named_attribute', properties: { data_type: kind }, values: { name, domain: 'corner' } });
	return {
		id: 'textures',
		name: 'Textures',
		version: 14,
		root: 'root',
		groups: {
			root: {
				name: 'Textures',
				interface: { inputs: [], outputs: [{ id: 'geometry', name: 'Geometry', type: 'geometry' }] },
				nodes: [
					{ id: 'sphere', type: 'geometry.uv_sphere', values: { segments: 24, rings: 12, radius: 1.7 } },
					store('uv', 'UVMap', 'vector2'),
					pattern,
					store('keep', 'expected', 'colour'),
					{ id: 'unlit', type: 'material.surface_unlit' },
					{ id: 'mat', type: 'material.surfacematerial' },
					{ id: 'set', type: 'geometry.set_material' },
					{ id: 'out', type: 'core.group_output' }
				],
				links: [
					{ id: 'l1', from: ['sphere', 'mesh'], to: ['uv', 'geometry'] },
					{ id: 'l2', from: ['sphere', 'uv_map'], to: ['uv', 'value'] },
					{ id: 'l3', from: ['uv', 'geometry'], to: ['keep', 'geometry'] },
					{ id: 'l4', from: ['p', output], to: ['keep', 'value'] },
					{ id: 'l5', from: ['p', output], to: ['unlit', 'emission_color'] },
					{ id: 'l6', from: ['unlit', 'out'], to: ['mat', 'surfaceshader'] },
					{ id: 'l7', from: ['keep', 'geometry'], to: ['set', 'geometry'] },
					{ id: 'l8', from: ['mat', 'out'], to: ['set', 'material'] },
					{ id: 'l9', from: ['set', 'geometry'], to: ['out', 'geometry'] }
				]
			}
		}
	};
}

/** The pattern at each corner, worked out by the engine and drawn by Material Preview. */
async function compared(page: Page, flow: object, wait = 0): Promise<Sampled> {
	const ran = await page.request.post('/api/run', { data: { workflow: flow } });
	const body = await ran.json();
	expect(body.ok, JSON.stringify(body)).toBe(true);
	return page.evaluate(
		async ({ run, wait }) => {
			const outputs = await new Promise<Record<string, unknown>>((done, fail) => {
				const ws = new WebSocket(`${location.origin.replace(/^http/, 'ws')}/api/runs/${run}`, ['jig', `jig-session.${localStorage.getItem('jig.session')}`]);
				ws.onmessage = (m) => {
					const e = JSON.parse(m.data);
					if (e.type === 'result') done(e.outputs);
					if (e.type === 'node_error' || e.type === 'done') fail(new Error(JSON.stringify(e)));
				};
			});
			const value = (outputs.geometry as { geometry: string }).geometry;
			const got = await fetch(`/api/geometry?value=${encodeURIComponent(value)}&materialx=true`);
			if (!got.ok) throw new Error(await got.text());
			const glb = await got.arrayBuffer();
			const harness = (await import(/* @vite-ignore */ '/e2e/material-points.ts')) as typeof import('./material-points.ts');
			return harness.sampled(glb, '_expected', wait);
		},
		{ run: body.run as string, wait }
	);
}

/** How far the two are apart at the worst corner, and at how many corners they're further than
    `within`. */
function apart(s: Sampled, within: number): { worst: number; off: number } {
	let worst = 0;
	let off = 0;
	s.drawn.forEach((d, i) => {
		// Drawn colours are what a float target holds above 0; the stored, clamped the same.
		const most = Math.max(...d.map((v, k) => Math.abs(Math.max(v, 0) - Math.max(s.stored[i][k], 0))));
		worst = Math.max(worst, most);
		if (most > within) off++;
	});
	return { worst, off };
}

const PATTERNS: [string, string, Values, string, string?][] = [
	['Noise 3D', 'material.noise3d', { amplitude_vector3: [0.45, 0.45, 0.45], pivot: 0.5 }, 'out_color3', 'color3'],
	['Noise 2D', 'material.noise2d', { amplitude_vector3: [0.45, 0.45, 0.45], pivot: 0.5, texcoord: [0, 0] }, 'out_color3', 'color3'],
	['Fractal 3D', 'material.fractal3d', { amplitude_float: 0.5 }, 'out_float', 'float'],
	['Fractal 2D', 'material.fractal2d', { amplitude_float: 0.5 }, 'out_float', 'float'],
	['Cell Noise 3D', 'material.cellnoise3d', {}, 'out'],
	['Cell Noise 2D', 'material.cellnoise2d', {}, 'out'],
	['Worley Noise 3D', 'material.worleynoise3d', {}, 'out_vector3', 'vector3'],
	['Worley Noise 2D', 'material.worleynoise2d', { style: 'Solid' }, 'out_float', 'float'],
	['Unified Noise 3D', 'material.unifiednoise3d', { type: 'Fractal', freq: [2, 2, 2] }, 'out'],
	['Unified Noise 2D', 'material.unifiednoise2d', { type: 'Worley', freq: [6, 6] }, 'out'],
	['Checkerboard', 'material.checkerboard', { uvtiling: [6.3, 4.1], uvoffset: [0.13, 0.07] }, 'out'],
	['Circle', 'material.circle', { radius: 0.3 }, 'out'],
	['Ramp 4', 'material.ramp4', { 'valuetl_color3': '#ff0000ff', 'valuebr_color3': '#00ffffff' }, 'out_color3', 'color3'],
	['Ramp', 'material.ramp', { type: 'box', num_intervals: 3, interval1: 0, interval2: 0.4, interval3: 1, 'color1': '#ff0000ff', 'color2': '#00ff00ff', 'color3': '#0000ffff' }, 'out'],
	['Ramp Radial', 'material.ramp', { type: 'radial', num_intervals: 3, interval1: 0, interval2: 0.4, interval3: 1, 'color1': '#ff0000ff', 'color2': '#00ff00ff', 'color3': '#0000ffff' }, 'out'],
	['Random Colour', 'material.randomcolor', { in_float: 0.3 }, 'out'],
	['Grid', 'material.grid', { uvtiling: [8, 8] }, 'out'],
	['Hexagon', 'material.hexagon', { radius: 0.4 }, 'out'],
	['Tiled Circles', 'material.tiledcircles', { uvtiling: [5, 5] }, 'out'],
	['Line', 'material.line', {}, 'out'],
	['Crosshatch', 'material.crosshatch', { uvtiling: [7, 5] }, 'out'],
	['Cloverleaf', 'material.cloverleaf', { radius: 0.4 }, 'out'],
	['Tiled Hexagons', 'material.tiledhexagons', { uvtiling: [4.37, 3.91], uvoffset: [0.11, 0.23] }, 'out'],
	['Image', 'material.image', { file: 'pic.png' }, 'out_color3', 'color3'],
	['Tiled Image', 'material.tiledimage', { file: 'pic.png', uvtiling: [3, 2] }, 'out_color3', 'color3']
];
// Left out: Fractal 3D's colour, whose shader the browser's software renderer takes minutes to
// build; and Hex Tiled Image, which three.js lays out with V turned over and blends made linear
// first, where MaterialX's GLSL does neither (docs/graph/fields.md#textures-on-geometry).

/** A 16×8 picture of many colours, in the files folder. */
async function putPicture(page: Page): Promise<void> {
	const status = await page.evaluate(async () => {
		const c = new OffscreenCanvas(16, 8);
		const g = c.getContext('2d')!;
		for (let y = 0; y < 8; y++) for (let x = 0; x < 16; x++) {
			g.fillStyle = `rgb(${(x * 53) % 256}, ${(y * 97 + x * 11) % 256}, ${(x * y * 29) % 256})`;
			g.fillRect(x, y, 1, 1);
		}
		const body = await c.convertToBlob({ type: 'image/png' });
		return (await fetch('/api/files/raw?path=pic.png', { method: 'PUT', body })).status;
	});
	expect(status).toBeLessThan(300);
}

test('MaterialX’s patterns on geometry are what Material Preview draws at the same points (F45g)', async ({ page }) => {
	test.setTimeout(180_000);
	await openLayout(page);
	await putPicture(page);
	for (const [label, type, values, output, dataType] of PATTERNS) {
		// A picture arrives a moment after its material is made.
		const s = await compared(page, workflow(type, values, output, dataType), type.includes('image') ? 1000 : 0);
		expect(s.drawn.length, label).toBeGreaterThan(1000);
		const { worst, off } = apart(s, 1e-3);
		expect.soft(off, `${label}: ${off} corners apart, ${worst.toFixed(4)} at most`).toBe(0);
	}
});
