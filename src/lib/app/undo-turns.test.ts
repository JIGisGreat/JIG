/* Undo and redo pressed while one runs wait their turn (docs/editors/window/saving-and-undo.md#how-it-works),
 * run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { jumpSteps, Turns } from './undo-turns.ts';

const later = (ms = 5) => new Promise((done) => setTimeout(done, ms));

test('turns asked while one runs run after it, in order', async () => {
	const seen: number[] = [];
	const counts: number[] = [];
	const turns = new Turns((n) => counts.push(n));
	const turn = (n: number) => async () => {
		await later();
		seen.push(n);
		return true;
	};
	const first = turns.add(turn(1));
	assert.equal(turns.busy, true);
	const rest = [turns.add(turn(2)), turns.add(turn(3))];
	assert.equal(turns.count, 2);
	await Promise.all([first, ...rest]);
	assert.deepEqual(seen, [1, 2, 3]);
	assert.equal(turns.count, 0);
	assert.equal(turns.busy, false);
	// Waiting: 1 (the first, until it starts), 0, 1, 2, then 1 and 0 as each starts.
	assert.deepEqual(counts, [1, 0, 1, 2, 1, 0]);
});

test('a turn that fails drops those waiting, and each still resolves', async () => {
	const seen: string[] = [];
	const turns = new Turns();
	let waitingAtFailure = -1;
	const failing = turns.add(async () => {
		await later();
		waitingAtFailure = turns.count;
		return false;
	});
	const ran = (what: string) => async () => {
		seen.push(what);
		return true;
	};
	const dropped = [1, 2].map((n) => turns.add(ran(`ran ${n}`)));
	await Promise.all([failing, ...dropped]);
	assert.equal(waitingAtFailure, 2);
	assert.deepEqual(seen, []);
	assert.equal(turns.busy, false);
	// Asked again later, one runs.
	await turns.add(ran('again'));
	assert.deepEqual(seen, ['again']);
});

test('a turn that throws counts as failed', async () => {
	const turns = new Turns();
	let ran = false;
	const thrown = turns.add(async () => {
		throw new Error('no');
	});
	const after = turns.add(async () => (ran = true));
	await Promise.all([thrown, after]);
	assert.equal(ran, false);
});

test('drop gives how many were waiting and leaves the running one', async () => {
	const turns = new Turns();
	let ran = 0;
	const running = turns.add(async () => {
		await later();
		ran++;
		return true;
	});
	const waiting = [turns.add(async () => !!++ran), turns.add(async () => !!++ran)];
	assert.equal(turns.drop(), 2);
	await Promise.all([running, ...waiting]);
	assert.equal(ran, 1);
	assert.equal(turns.drop(), 0);
});

test('a jump ends once a step is added during it, leaving the new one done', async () => {
	let at = 3;
	let added = 0;
	const undone: number[] = [];
	const went = await jumpSteps(0, () => at, () => added, async () => {
		await later();
		undone.push(at--);
		// A change made while it was undone: pushed once it's done, after its place.
		at++;
		added++;
		return true;
	});
	assert.equal(went, true);
	assert.deepEqual(undone, [3]);
	assert.equal(at, 3);
});

test('a jump ends when a step is added while it waits to undo', async () => {
	let added = 0;
	let undone = 0;
	await jumpSteps(0, () => 2, () => added, async (_back, stale) => {
		await later();
		added++;
		if (!stale()) undone++;
		return true;
	});
	assert.equal(undone, 0);
});
