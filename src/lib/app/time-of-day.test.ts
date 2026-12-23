/* One time of day everywhere (QA-132), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { dateTimeOf, dueIsPast, timeOf } from './time-of-day.ts';

const nine = new Date(2026, 11, 12, 9, 5, 7);
const two = new Date(2026, 11, 12, 2, 0);

test('a time of day takes the language’s own hours, never a padded hour with AM or PM', () => {
	const en = timeOf(two, 'en-CA');
	assert.match(en, /^2:00\s?a\.?m\.?$/i);
	assert.doesNotMatch(en, /^02/);
	assert.equal(timeOf(nine, 'en-GB'), '09:05');
	assert.match(timeOf(nine, 'en-CA', true), /^9:05:07/);
});

test('a due time already past is past, one still to come or a date alone isn’t', () => {
	const now = new Date(2026, 11, 12, 10, 0);
	assert.equal(dueIsPast('2026-12-12T09:00', now), true);
	assert.equal(dueIsPast('2026-12-12T11:00', now), false);
	assert.equal(dueIsPast('2026-12-12', now), false);
});

test('a task that has just come due is due, not past, until a minute after its time', () => {
	assert.equal(dueIsPast('2026-12-12T10:00', new Date(2026, 11, 12, 10, 0, 0)), false);
	assert.equal(dueIsPast('2026-12-12T10:00', new Date(2026, 11, 12, 10, 0, 45)), false);
	assert.equal(dueIsPast('2026-12-12T10:00', new Date(2026, 11, 12, 10, 1, 0)), true);
});

test('a date and its time come from one format, with the language’s own joiner', () => {
	const d = new Date(2026, 9, 6, 9, 0);
	const parts = { weekday: 'short', day: 'numeric', month: 'short' } as const;
	const en = dateTimeOf(d, 'en-CA', parts);
	assert.match(en, /Oct/);
	assert.match(en, /9:00\s?a\.?m\.?/i);
	assert.notEqual(en, `${d.toLocaleDateString('en-CA', parts)} ${timeOf(d, 'en-CA')}`, 'the joiner is the language’s (a comma), not a space');
	const fr = dateTimeOf(d, 'fr-CA', parts);
	assert.match(fr, /oct/i);
	assert.match(fr, /9\s?h\s?00/);
	assert.notEqual(fr, `${d.toLocaleDateString('fr-CA', parts)} ${timeOf(d, 'fr-CA')}`);
});
