/* Whether a drag changed what a live run sees (./run-shape.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { GraphEdge, GraphNode } from '../convert.svelte.ts';
import { sameRun, type RunShape } from './run-shape.ts';

const groups = {};

function node(id: string, values: Record<string, unknown> = {}): GraphNode {
	return { id, type: 'jig', position: { x: 0, y: 0 }, data: { type: 'math.math', values, properties: {}, ui: {} } };
}

function shape(nodes: GraphNode[], edges: GraphEdge[] = [], iface = '{}'): RunShape {
	return { groups, root: 'root', paths: 'root', live: new Map([['root', { nodes, edges, iface }]]) };
}

const edge: GraphEdge = { id: 'l', source: 'a', sourceHandle: 'out:value', target: 'b', targetHandle: 'in:a' };
const nodes = Array.from({ length: 500 }, (_, i) => node(`n${i}`, { a: i }));
const before = shape(nodes, [edge]);

test('moving nodes changes nothing a run sees', () => {
	const moved = nodes.map((n, i) => (i % 2 ? { ...n, position: { x: 10, y: 20 }, dragging: true, selected: true } : n));
	assert.equal(sameRun(before, shape(moved, [edge])), true);
});

test('a frame fitted around them, or a node framed, changes nothing a run sees', () => {
	const fitted = nodes.map((n, i) => (i === 3 ? { ...n, data: { ...n.data, ui: { width: 400, height: 300 }, parent: 'f' } } : n));
	assert.equal(sameRun(before, shape(fitted, [edge])), true);
});

test('a value, a mute, a viewer, a node or a link changed is a change', () => {
	const at = (i: number, data: Partial<GraphNode['data']>) => nodes.map((n, k) => (k === i ? { ...n, data: { ...n.data, ...data } } : n));
	assert.equal(sameRun(before, shape(at(7, { values: { a: 99 } }), [edge])), false);
	assert.equal(sameRun(before, shape(at(7, { mute: true }), [edge])), false);
	assert.equal(sameRun(before, shape(at(7, { ui: { viewer: true } }), [edge])), false);
	assert.equal(sameRun(before, shape(nodes.slice(1), [edge])), false);
	assert.equal(sameRun(before, shape(nodes, [])), false);
	assert.equal(sameRun(before, shape(nodes, [{ ...edge, targetHandle: 'in:b' }])), false);
	assert.equal(sameRun(before, shape(nodes, [{ ...edge, data: { order: 1 } }])), false);
	assert.equal(sameRun(before, shape(nodes, [edge], '{"inputs":[1]}')), false);
});

test('nothing to compare with, or other groups, is a change', () => {
	assert.equal(sameRun(null, before), false);
	assert.equal(sameRun(before, { ...before, groups: {} }), false);
	assert.equal(sameRun(before, { ...before, paths: 'root/g' }), false);
});
