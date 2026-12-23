/* The Calendar editor's dates (docs/editors/calendar.md), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { iso_day } from '#lib/utils/calendar.ts';
import { lanes, minutesBetween, occurrenceStart, placeTimed, rangeName, rangeOf, shifted, stepped, wall, type Span } from './dates.ts';

const day = (text: string) => wall(text);
const days = (r: { days: Date[] }) => r.days.map(iso_day);
const OPTS = { first: 1, days: 3, weekends: true };

test('each view shows its days, weeks starting on the locale’s first day', () => {
	// Wednesday 11 November 2026.
	const wed = day('2026-11-11');
	assert.deepEqual(days(rangeOf('day', wed, OPTS)), ['2026-11-11']);
	assert.deepEqual(days(rangeOf('week', wed, OPTS)), ['2026-11-09', '2026-11-10', '2026-11-11', '2026-11-12', '2026-11-13', '2026-11-14', '2026-11-15']);
	assert.equal(days(rangeOf('week', wed, { ...OPTS, first: 0 }))[0], '2026-11-08');
	assert.deepEqual(days(rangeOf('week', wed, { ...OPTS, weekends: false })).length, 5);
	assert.deepEqual(days(rangeOf('days', wed, OPTS)), ['2026-11-11', '2026-11-12', '2026-11-13']);
	// November 2026's weeks, Monday first: from 26 October to 6 December.
	const month = rangeOf('month', wed, OPTS);
	assert.equal(iso_day(month.start), '2026-10-26');
	assert.equal(iso_day(month.end), '2026-12-07');
	assert.equal(month.days.length, 42);
});

test('the arrows step by the view, a month keeping its day where it can', () => {
	assert.equal(iso_day(stepped('week', day('2026-11-11'), 1, 3)), '2026-11-18');
	assert.equal(iso_day(stepped('days', day('2026-11-11'), -1, 4)), '2026-11-07');
	assert.equal(iso_day(stepped('month', day('2026-01-31'), 1, 3)), '2026-02-28');
	assert.equal(iso_day(stepped('month', day('2026-12-15'), 1, 3)), '2027-01-15');
});

test('the range is named as the locale writes it', () => {
	const wed = day('2026-11-11');
	assert.equal(rangeName('month', rangeOf('month', wed, OPTS), wed, 'en-CA'), 'November 2026');
	assert.match(rangeName('week', rangeOf('week', wed, OPTS), wed, 'en-GB'), /^9\s?.\s?15 November 2026$/);
});

test('wall-clock times move on the clock face, days by whole days', () => {
	assert.equal(shifted('2026-11-09T23:30', 90), '2026-11-10T01:00');
	// The night Toronto's clocks go back is still a clock face's hour.
	assert.equal(shifted('2026-11-01T00:30', 120), '2026-11-01T02:30');
	assert.equal(shifted('2026-11-09', 1440 * 3), '2026-11-12');
	assert.equal(shifted('2026-11-09', -1440), '2026-11-08');
	assert.equal(minutesBetween('2026-11-09T09:00', '2026-11-10T10:30'), 1530);
});

const span = (key: string, from: string, to: string, all_day = false): Span => ({ key, from: wall(from), to: wall(to), all_day });

test('timed events overlapping sit side by side, as Google lays them out', () => {
	const placed = placeTimed(
		[
			span('a', '2026-11-09T09:00', '2026-11-09T11:00'),
			span('b', '2026-11-09T09:30', '2026-11-09T10:00'),
			span('c', '2026-11-09T10:00', '2026-11-09T10:30'),
			span('d', '2026-11-09T13:00', '2026-11-09T14:00'),
			// Past midnight: a piece on each day.
			span('e', '2026-11-09T23:00', '2026-11-10T01:00')
		],
		[day('2026-11-09'), day('2026-11-10')]
	);
	const by = Object.fromEntries(placed.map((p) => [`${p.key}${p.day}`, p]));
	assert.deepEqual([by.a0.col, by.a0.cols], [0, 2]);
	assert.deepEqual([by.b0.col, by.b0.cols], [1, 2]);
	// b has ended, so c takes its column.
	assert.deepEqual([by.c0.col, by.c0.cols], [1, 2]);
	assert.deepEqual([by.d0.col, by.d0.cols], [0, 1]);
	assert.deepEqual([by.e0.top, by.e0.bottom, by.e1.top, by.e1.bottom], [1380, 1440, 0, 60]);
});

test('all-day events take lanes, longer ones first, a day long or more among them', () => {
	const week = rangeOf('week', day('2026-11-11'), OPTS).days;
	const laid = lanes(
		[
			span('trip', '2026-11-10', '2026-11-13', true),
			span('holiday', '2026-11-11', '2026-11-12', true),
			span('flight', '2026-11-12T20:00', '2026-11-14T08:00'),
			span('meeting', '2026-11-11T09:00', '2026-11-11T10:00')
		],
		week
	);
	const by = Object.fromEntries(laid.map((l) => [l.key, l]));
	assert.deepEqual([by.trip.first, by.trip.last, by.trip.lane], [1, 3, 0]);
	assert.deepEqual([by.holiday.first, by.holiday.last, by.holiday.lane], [2, 2, 1]);
	assert.deepEqual([by.flight.first, by.flight.last, by.flight.lane], [3, 5, 1]);
	assert.equal(by.meeting, undefined);
	// In Month, timed ones are laid on their day too.
	assert.equal(lanes([span('meeting', '2026-11-11T09:00', '2026-11-11T10:00')], week, true)[0].first, 2);
});

test('an occurrence’s planned start is only a date or time after the last @', () => {
	assert.equal(occurrenceStart('abc@google.com@2026-11-10T09:00'), '2026-11-10T09:00');
	assert.equal(occurrenceStart('abc@2026-11-10'), '2026-11-10');
	assert.equal(occurrenceStart('abc@google.com'), null);
	assert.equal(occurrenceStart('abc'), null);
	assert.equal(occurrenceStart('@2026-11-10'), null);
});
