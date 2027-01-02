/* Moving through a menu or a dropdown by key (`menu-keys.ts`), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { menuKey, stepIndex } from './menu-keys.ts';
import type { PopupMenuItem } from './popup-menu.ts';

test('Up and Down go round, Home and End to the ends, starting from the first or last', () => {
	assert.equal(stepIndex('ArrowDown', 3, -1), 0);
	assert.equal(stepIndex('ArrowUp', 3, -1), 2);
	assert.equal(stepIndex('ArrowDown', 3, 2), 0);
	assert.equal(stepIndex('ArrowUp', 3, 0), 2);
	assert.equal(stepIndex('Home', 3, 1), 0);
	assert.equal(stepIndex('End', 3, 1), 2);
	assert.equal(stepIndex('a', 3, 1), null);
	assert.equal(stepIndex('ArrowDown', 0, -1), null);
});

const item = (id: string, more: Partial<PopupMenuItem> = {}): PopupMenuItem => ({ id, label: id, ...more });
const sub = [item('s1', { disabled: true }), item('s2'), item('s3')];
const root = [item('a'), item('b', { disabled: true }), item('c', { children: sub }), item('d')];

test('a menu reaches disabled items and keeps to the depth pointed at', () => {
	assert.deepEqual(menuKey('ArrowDown', [root], [], null), { to: { depth: 0, id: 'a' }, keep: 0 });
	assert.deepEqual(menuKey('ArrowDown', [root], [], { depth: 0, id: 'a' }), { to: { depth: 0, id: 'b' }, keep: 0 });
	assert.deepEqual(menuKey('ArrowDown', [root], [], { depth: 0, id: 'd' }), { to: { depth: 0, id: 'a' }, keep: 0 });
	// Moving in a submenu keeps it open; moving in its parent closes it.
	assert.deepEqual(menuKey('ArrowDown', [root, sub], ['c'], { depth: 1, id: 's2' }), { to: { depth: 1, id: 's3' }, keep: 1 });
	assert.deepEqual(menuKey('ArrowUp', [root, sub], ['c'], null), { to: { depth: 0, id: 'd' }, keep: 0 });
});

test('Right, Enter and Space open a submenu onto its first enabled item; Left closes it', () => {
	const at = { depth: 0, id: 'c' };
	const opened = { to: { depth: 1, id: 's2' }, keep: 0, opens: 'c' };
	assert.deepEqual(menuKey('ArrowRight', [root], [], at), opened);
	assert.deepEqual(menuKey('Enter', [root], [], at), opened);
	assert.deepEqual(menuKey(' ', [root], [], at), opened);
	assert.deepEqual(menuKey('ArrowLeft', [root, sub], ['c'], { depth: 1, id: 's3' }), { to: at, keep: 0 });
	assert.equal(menuKey('ArrowLeft', [root], [], at), null);
	// Right to left, the arrows swap.
	assert.deepEqual(menuKey('ArrowLeft', [root], [], at, true), opened);
	assert.deepEqual(menuKey('ArrowRight', [root, sub], ['c'], { depth: 1, id: 's2' }, true), { to: at, keep: 0 });
});

test('Enter and Space pick an item; Right on one without a submenu does nothing', () => {
	const at = { depth: 0, id: 'a' };
	assert.deepEqual(menuKey('Enter', [root], [], at), { to: at, keep: 0, pick: root[0] });
	assert.deepEqual(menuKey(' ', [root, sub], ['c'], { depth: 1, id: 's2' }), { to: { depth: 1, id: 's2' }, keep: 1, pick: sub[1] });
	assert.equal(menuKey('ArrowRight', [root], [], at), null);
	assert.equal(menuKey('Enter', [root], [], null), null);
});

test('a disabled item is pointed at, never picked or opened', () => {
	const at = { depth: 0, id: 'b' };
	const closed = { ...item('e', { disabled: true, children: sub }) };
	for (const key of ['Enter', ' ', 'ArrowRight']) {
		assert.deepEqual(menuKey(key, [root], [], at), { to: at, keep: 0 });
		assert.deepEqual(menuKey(key, [[closed]], [], { depth: 0, id: 'e' }), { to: { depth: 0, id: 'e' }, keep: 0 });
	}
});

test('a submenu that has gone leaves the keys in its parent', () => {
	assert.deepEqual(menuKey('ArrowDown', [root], ['c'], { depth: 1, id: 's2' }), { to: { depth: 0, id: 'a' }, keep: 0 });
});
