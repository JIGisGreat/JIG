import { test } from 'node:test';
import assert from 'node:assert/strict';
import { asClock, clockText, DEFAULT_CLOCK, untilTick } from './clock.ts';

const at = new Date(2026, 10, 9, 17, 5, 30, 250);

test('saved settings keep defaults for what is missing or unknown', () => {
	assert.deepEqual(asClock(null), DEFAULT_CLOCK);
	assert.deepEqual(asClock({ date: 'huge', hours: '24', seconds: true, weekday: false }), { date: 'month', weekday: false, hours: '24', seconds: true });
});

test('the clock in the language it is shown in', () => {
	const p = { date: 'off', weekday: false, hours: '24', seconds: false } as const;
	assert.equal(clockText(at, p, 'en-CA'), '17:05');
	assert.match(clockText(at, { ...p, hours: '12' }, 'en-CA'), /^5:05\s?p\.m\.$/);
	assert.equal(clockText(at, { ...p, seconds: true }, 'en-CA'), '17:05:30');
	assert.match(clockText(at, { ...p, date: 'month', weekday: true }, 'en-CA'), /Mon.*Nov.*9.*17:05/);
	assert.match(clockText(at, { ...p, date: 'numbers' }, 'en-CA'), /2026-11-09.*17:05/);
	assert.match(clockText(at, { ...p, date: 'month' }, 'fr-CA'), /9 nov.*17 h 05|9 nov.*17:05/);
});

test('it ticks at the next minute, or second', () => {
	assert.equal(untilTick(at, { ...DEFAULT_CLOCK, seconds: false }), 29_750);
	assert.equal(untilTick(at, { ...DEFAULT_CLOCK, seconds: true }), 750);
});
