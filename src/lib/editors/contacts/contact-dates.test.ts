/* A contact's next birthday and anniversary (docs/editors/contact.md#layout), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { iso_day } from '#lib/utils/calendar.ts';
import { nextDate } from './contact-dates.ts';

const today = new Date(2026, 10, 8);
const next = (v: string, from = today) => {
	const got = nextDate(v, from);
	return got && { on: iso_day(got.on), days: got.days, years: got.years };
};

test('a birthday comes next this year or the next, with the age turned', () => {
	assert.deepEqual(next('1990-12-01'), { on: '2026-12-01', days: 23, years: 36 });
	assert.deepEqual(next('1990-03-04'), { on: '2027-03-04', days: 116, years: 37 });
	assert.deepEqual(next('1990-11-08'), { on: '2026-11-08', days: 0, years: 36 });
});

test('one kept without its year has no age', () => {
	assert.deepEqual(next('--12-25'), { on: '2026-12-25', days: 47, years: null });
});

test('29 February is the 28th in other years', () => {
	assert.deepEqual(next('2000-02-29'), { on: '2027-02-28', days: 112, years: 27 });
	assert.deepEqual(next('2000-02-29', new Date(2027, 11, 1)), { on: '2028-02-29', days: 90, years: 28 });
});

test('what isn’t a date gives nothing', () => {
	assert.equal(nextDate('', today), null);
	assert.equal(nextDate('soon', today), null);
	assert.equal(nextDate('2026-13-01', today), null);
});
