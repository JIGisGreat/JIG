import { test } from 'node:test';
import assert from 'node:assert/strict';
import { reconcile } from './reconcile.ts';

const doc = () => ({
	name: 'W',
	components: [
		{ id: 'a', props: { label: { kind: 'static', value: 'Run' } } },
		{ id: 'b', props: { text: { kind: 'static', value: 'Hi' } } }
	]
});

test('a changed property is set, and everything else stays the same object', () => {
	const into = doc();
	const [a, b] = into.components;
	const from = doc();
	from.components[0]!.props.label!.value = 'Run faster';
	assert.equal(reconcile(into, from), into);
	assert.deepEqual(into, from);
	assert.equal(into.components[0], a);
	assert.equal(into.components[1], b);
	assert.equal(into.components[1].props, b.props);
});

test('objects in a list are matched by id: one added before or moved stays itself', () => {
	const into = doc();
	const [a, b] = into.components;
	const from = doc();
	from.components.reverse();
	from.components.unshift({ id: 'c', props: {} } as never);
	reconcile(into, from);
	assert.deepEqual(into, from);
	assert.equal(into.components[1], b);
	assert.equal(into.components[2], a);
});

test('removed keys and items go; a value of another shape replaces the old', () => {
	const into: Record<string, unknown> = { ...doc(), page: { w: 1 }, tags: ['x', 'y'] };
	const from = { name: 'W', components: [doc().components[1]], page: null, tags: ['y'] };
	reconcile(into, from);
	assert.deepEqual(into, from);
});

test('keys come out in the order given, so it stringifies as the value given does', () => {
	const into: Record<string, unknown> = { b: 2 };
	const from = { a: 1, b: 2 };
	reconcile(into, from);
	assert.equal(JSON.stringify(into), JSON.stringify(from));
});

test('a list without ids, or with an id twice, still comes out as given', () => {
	const into = { rows: [{ v: 1 }, { v: 2 }], twice: [{ id: 'x', n: 1 }] };
	const from = { rows: [{ v: 2 }], twice: [{ id: 'x', n: 2 }, { id: 'x', n: 3 }] };
	reconcile(into, from);
	assert.deepEqual(into, from);
	assert.notEqual(into.twice[0], into.twice[1]);
});

test('an object that keeps its key order when it is changed is given back as `from`, to be put in place', () => {
	// What a `$state` proxy does with a key deleted and set again (E141).
	const into = new Proxy({ b: 1, a: 2 }, { ownKeys: () => ['b', 'a'] });
	const from = { a: 2, b: 1 };
	assert.equal(reconcile(into, from), from);
});
