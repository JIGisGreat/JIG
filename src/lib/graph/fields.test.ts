/* Which sockets carry a field, as the engine's `compiler/fields.py` works it out
   (docs/graph/fields.md#where-a-field-goes), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fieldNode, fieldsOf, key, type FieldLink, type FieldNode } from './fields.ts';
import type { NodeDescriptor } from './types.ts';

function def(kind: NodeDescriptor['kind'], inputs: [string, boolean][], outputs: [string, 'source' | 'dependent' | undefined][]): NodeDescriptor {
	return {
		kind,
		inputs: inputs.map(([id, field]) => ({ id, field })),
		outputs: outputs.map(([id, field]) => ({ id, field }))
	} as unknown as NodeDescriptor;
}

const POSITION = def('node', [], [['position', 'source']]);
const MATH = def('node', [['a', true], ['b', true]], [['result', 'dependent']]);
const TRANSFORM = def('node', [['translation', false]], [['geometry', undefined]]);
const REROUTE = def('reroute', [['input', false]], [['output', undefined]]);

function nodes(made: [string, NodeDescriptor][]): FieldNode[] {
	return made.flatMap(([id, d]) => fieldNode(id, d) ?? []);
}

let n = 0;
const link = (source: string, out: string, target: string, inp: string): FieldLink => ({
	id: `l${n++}`,
	source,
	sourceHandle: `out:${out}`,
	target,
	targetHandle: `in:${inp}`
});

test('a field goes on through a node that takes one, and is refused where one value goes', () => {
	const into = link('m', 'result', 'r', 'input');
	const refused = link('r', 'output', 't', 'translation');
	const found = fieldsOf(
		nodes([['p', POSITION], ['m', MATH], ['r', REROUTE], ['t', TRANSFORM]]),
		[link('p', 'position', 'm', 'a'), into, refused]
	);
	assert.ok(found.outputs.has(key('m', 'out:result')));
	assert.ok(found.outputs.has(key('r', 'out:output')));
	assert.ok(found.fed.has(key('t', 'in:translation')));
	assert.deepEqual([...found.refused], [refused.id]);
});

test('a node that takes a field, given one value, gives one value', () => {
	const found = fieldsOf(nodes([['m', MATH], ['m2', MATH], ['p', POSITION]]), [link('m', 'result', 'm2', 'a')]);
	assert.ok(!found.outputs.has(key('m', 'out:result')));
	assert.ok(!found.outputs.has(key('m2', 'out:result')));
	assert.equal(found.refused.size, 0);
});

test('a type with no field socket needs no place in the rule', () => {
	assert.equal(fieldNode('t', TRANSFORM), undefined);
	assert.ok(fieldNode('g', def('group', [], [])));
});

test("a field worked out on another geometry doesn't make the node's outputs fields", () => {
	const sample = def('node', [['value', true], ['index', true]], [['value', 'dependent']]);
	sample.inputs[0].field_on = 'geometry';
	const made = nodes([['p', POSITION], ['s', sample], ['t', TRANSFORM]]);
	const found = fieldsOf(made, [link('p', 'position', 's', 'value'), link('s', 'value', 't', 'translation')]);
	assert.ok(!found.outputs.has(key('s', 'out:value')));
	assert.equal(found.refused.size, 0);
	const indexed = fieldsOf(made, [link('p', 'position', 's', 'index')]);
	assert.ok(indexed.outputs.has(key('s', 'out:value')));
});

test('an input whose type a property gives takes a field only when that type is a field', () => {
	const sw = {
		kind: 'node',
		properties: [{ id: 'data_type', default: 'float' }],
		inputs: [{ id: 'false', type: null, type_from: 'data_type', field: true }],
		outputs: [{ id: 'output', type: null, type_from: 'data_type', field: 'dependent' }]
	} as unknown as NodeDescriptor;
	const into = link('p', 'position', 's', 'false');
	assert.equal(fieldNode('s', sw, { data_type: 'string' }), undefined); // so a field into it is refused
	assert.deepEqual([...fieldsOf(nodes([['p', POSITION]]), [into]).refused], [into.id]);
	const number = fieldNode('s', sw, { data_type: 'float' })!;
	assert.ok(fieldsOf([...nodes([['p', POSITION]]), number], [into]).outputs.has(key('s', 'out:output')));
});

test('a muted node passes a field on to the output its input goes through', () => {
	const muted: FieldNode = {
		id: 'm',
		takes: 'any',
		sources: [],
		dependents: [],
		muted: { inputs: [{ handle: 'in:a', type: 'float' }, { handle: 'in:b', type: 'float' }], outputs: [{ handle: 'out:result', type: 'float' }] }
	};
	const out = link('m', 'result', 't', 'translation');
	// B linked and A not: B goes through, as the engine's `internal_input` picks.
	const found = fieldsOf([...nodes([['p', POSITION], ['t', TRANSFORM]]), muted], [link('p', 'position', 'm', 'b'), out]);
	assert.ok(found.outputs.has(key('m', 'out:result')));
	assert.deepEqual([...found.refused], [out.id]);
});
