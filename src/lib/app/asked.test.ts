import { test } from 'node:test';
import assert from 'node:assert/strict';
import { askedBy, toldAsEnded } from './asked.ts';

const task = { kind: 'task', id: 't1', title: 'Tidy' } as const;
const automation = { kind: 'automation', id: 'a1', name: 'Morning', trigger: { id: 'x', kind: 'schedule' } } as const;

test('runs from an editor, a chat or a task are asked for, not automations’ or widgets’', () => {
	assert.equal(askedBy(undefined), true);
	assert.equal(askedBy({ kind: 'user' }), true);
	assert.equal(askedBy(task), true);
	assert.equal(askedBy({ kind: 'chat', id: 'c', title: 'C' }), true);
	assert.equal(askedBy({ kind: 'chat', id: 'c', title: 'C', widget: 'w' }), false);
	assert.equal(askedBy(automation), false);
});

test('a failed task’s notice is told by its run’s end, once', () => {
	assert.equal(toldAsEnded({ outcome: 'failed', run: 'r1', origin: task }), true);
	// An automation's run is told only by its notice.
	assert.equal(toldAsEnded({ outcome: 'failed', run: 'r2', origin: automation }), false);
	// A task that couldn't run has no run that ends.
	assert.equal(toldAsEnded({ origin: task }), false);
	assert.equal(toldAsEnded({}), false);
});
