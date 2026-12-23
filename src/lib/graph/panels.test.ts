/* A node's sockets laid out in its panels, and their fold kept with the node
   (docs/graph/nodes/menus-and-panels.md#panels), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { laidOut, listPanels, nodePanels, panelOff, panelOpen, userPanels, withPanel } from './panels.ts';
import type { GraphNodeData, GroupInterface, NodeDescriptor, PanelDescriptor, ResolvedSocket } from './types.ts';

const sock = (id: string, panel?: string, virtual?: boolean) => ({ id, handle: `in:${id}`, panel, virtual }) as unknown as ResolvedSocket;
const COAT: PanelDescriptor = { id: 'coat', name: 'Coat', toggle: 'coat_weight' };
const SHEEN: PanelDescriptor = { id: 'sheen', name: 'Sheen' };

test('sockets outside panels come first, then each panel, then the empty sockets', () => {
	const inputs = [sock('base'), sock('coat_weight', 'coat'), sock('coat_colour', 'coat'), sock('lost', 'gone'), sock('__virtual', undefined, true)];
	const outputs = [sock('out'), sock('coat_out', 'coat')];
	const laid = laidOut([COAT, SHEEN], inputs, outputs);
	assert.deepEqual(laid.inputs.map((s) => s.id), ['base', 'lost']); // a panel it doesn't have: outside
	assert.deepEqual(laid.outputs.map((s) => s.id), ['out']);
	assert.equal(laid.panels.length, 1); // Sheen has nothing shown
	const [coat] = laid.panels;
	assert.equal(coat.toggle?.id, 'coat_weight');
	assert.deepEqual(coat.inputs.map((s) => s.id), ['coat_colour']); // the toggle is in the header
	assert.deepEqual(coat.outputs.map((s) => s.id), ['coat_out']);
	assert.deepEqual(laid.after_inputs.map((s) => s.id), ['__virtual']);
});

test("an item list in a panel has its items and its empty socket there, drawn even with none", () => {
	const inputs = [sock('model'), sock('max_steps', 'advanced'), sock('temperature', 'advanced'), sock('__virtual:options', 'advanced', true), sock('__virtual', undefined, true)];
	const advanced: PanelDescriptor = { id: 'advanced', name: 'Advanced' };
	const laid = laidOut([advanced], inputs, []);
	assert.deepEqual(laid.inputs.map((s) => s.id), ['model']);
	assert.deepEqual(laid.panels[0].inputs.map((s) => s.id), ['max_steps', 'temperature', '__virtual:options']);
	assert.deepEqual(laid.after_inputs.map((s) => s.id), ['__virtual']);
	// A panel holding a list is drawn for its Add row though nothing in it is shown.
	assert.equal(laidOut([advanced], [sock('model')], []).panels.length, 0);
	assert.equal(laidOut([advanced], [sock('model')], [], new Set(['advanced'])).panels.length, 1);
	const def = { items: [{ id: 'options', panel: 'advanced' }, { id: 'out', panel: 'x', output: true }, { id: 'plain' }] } as unknown as NodeDescriptor;
	assert.deepEqual([...listPanels(def)], ['advanced']);
});

test('a node without panels has its sockets as they are', () => {
	const laid = laidOut([], [sock('a', 'coat'), sock('v', undefined, true)], []);
	assert.deepEqual(laid.inputs.map((s) => s.id), ['a']);
	assert.deepEqual(laid.after_inputs.map((s) => s.id), ['v']);
});

test("a group's nodes take the interface's panels, others their type's", () => {
	const iface: GroupInterface = { inputs: [], outputs: [], panels: [SHEEN] };
	const inner: GroupInterface = { inputs: [], outputs: [], panels: [COAT] };
	const data = { group: 'g', ui: {} } as unknown as GraphNodeData;
	const def = (kind: string, panels?: PanelDescriptor[]) => ({ kind, panels }) as unknown as NodeDescriptor;
	assert.deepEqual(nodePanels(def('group'), data, iface, () => inner), [COAT]);
	assert.deepEqual(nodePanels(def('group_input'), data, iface, () => inner), [SHEEN]);
	assert.deepEqual(nodePanels(def('node', [COAT]), data, iface, () => inner), [COAT]);
	assert.deepEqual(nodePanels(undefined, data, iface, () => inner), []);
});

test("a group's panels are the user's, drawn as typed; a type's are the engine's, translated", () => {
	const def = (kind: string) => ({ kind }) as unknown as NodeDescriptor;
	assert.deepEqual(['group', 'group_input', 'group_output', 'node'].map((k) => userPanels(def(k))), [true, true, true, false]);
	assert.equal(userPanels(undefined), false);
});

test('panels start folded, opened ones kept with the node', () => {
	const data = { ui: {} } as unknown as GraphNodeData;
	assert.equal(panelOpen(data, 'coat'), false);
	const opened = withPanel(undefined, 'coat', true);
	assert.deepEqual(opened, { coat: true });
	assert.equal(panelOpen({ ui: { panels: opened } } as unknown as GraphNodeData, 'coat'), true);
	assert.equal(withPanel(opened, 'coat', false), undefined); // nothing left to keep
	// In a group that can't be changed, the area's own fold wins.
	assert.equal(panelOpen({ ui: { panels: opened } } as unknown as GraphNodeData, 'coat', { coat: false }), false);
});

test("a panel is greyed while its unlinked toggle is off or 0, never while it's linked", () => {
	const toggle = sock('coat_weight', 'coat');
	const row = { panel: COAT, toggle, outputs: [], inputs: [sock('coat_colour', 'coat')] };
	const off = (v: unknown, linked = false) => panelOff(row, () => v, () => linked);
	assert.equal(off(false), true);
	assert.equal(off(0), true);
	assert.equal(off(true), false);
	assert.equal(off(0.25), false);
	assert.equal(off(0, true), false); // linked: its value isn't known
	assert.equal(panelOff({ ...row, toggle: undefined }, () => 0, () => false), false); // no toggle
});
