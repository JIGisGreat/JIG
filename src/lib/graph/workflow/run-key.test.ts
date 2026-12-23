/* What a live run sees of the document (./run-shape.ts `runKey`), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { GroupInterface, WorkflowDoc } from '../types.ts';
import { runKey } from './run-shape.ts';

function doc(iface: GroupInterface): WorkflowDoc {
	return { root: 'root', groups: { root: { name: 'Root', interface: iface, nodes: [], links: [] } } } as unknown as WorkflowDoc;
}

const plain: GroupInterface = {
	inputs: [{ id: 'a', name: 'A', type: 'bool', default: true }, { id: 'b', name: 'B', type: 'float', default: 1 }],
	outputs: [{ id: 'r', name: 'Result', type: 'float' }]
};

test("an interface's panels, and the panel a socket is in, change nothing a run sees", () => {
	const paneled: GroupInterface = {
		inputs: [{ ...plain.inputs[0], panel: 'p1' }, { ...plain.inputs[1], panel: 'p2' }],
		outputs: [{ ...plain.outputs[0], panel: 'p1' }],
		panels: [{ id: 'p2', name: 'Renamed' }, { id: 'p1', name: 'Settings', toggle: 'a' }]
	};
	assert.equal(runKey(doc(paneled)), runKey(doc(plain)));
});

test("a socket's name, type and default still do", () => {
	const key = runKey(doc(plain));
	for (const change of [{ name: 'Z' }, { type: 'int' }, { default: 2 }]) {
		const changed = { ...plain, inputs: [plain.inputs[0], { ...plain.inputs[1], ...change }] };
		assert.notEqual(runKey(doc(changed)), key);
	}
});
