/* Calendars' weeks as the locale has them (docs/architecture/i18n/language.md#dates-and-numbers),
   run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { arrow_step, decade_of, first_weekday, get_calendar_days, period_cells, period_off, weekday_names, zoned_input } from './calendar.ts';

test("a week starts on the locale's first day, with its weekdays' names", () => {
    assert.equal(first_weekday('en-CA'), 0);
    assert.equal(first_weekday('fr-FR'), 1);
    assert.equal(first_weekday('not a locale'), 1);
    assert.deepEqual(weekday_names('en-CA', 0).slice(0, 2), ['Sun', 'Mon']);
    assert.equal(weekday_names('fr-FR', 1)[0], 'lun.');
});

test('a month starts in the column of its first weekday', () => {
    // November 2026 starts on a Sunday.
    assert.equal(get_calendar_days(2026, 10, 0)[0].date.getDate(), 1);
    const monday = get_calendar_days(2026, 10, 1);
    assert.equal(monday[0].date.getDate(), 26);
    assert.equal(monday[6].date.getDate(), 1);
    assert.equal(monday.length, 42);
});

test('zoomed out, a year is twelve months and a decade twelve years, the outer two muted', () => {
    assert.deepEqual(period_cells('months', 2026).map((c) => c.value), [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]);
    const years = period_cells('years', 2026);
    assert.equal(decade_of(2026), 2020);
    assert.deepEqual([years[0].value, years[1].value, years[11].value], [2019, 2020, 2030]);
    assert.deepEqual(years.filter((c) => c.outside).map((c) => c.value), [2019, 2030]);
    // A month is off only when every day of it is outside the range; a year likewise.
    assert.equal(period_off(2026, 10, new Date(2026, 10, 30)), false);
    assert.equal(period_off(2026, 9, new Date(2026, 10, 1)), true);
    assert.equal(period_off(2027, undefined, undefined, new Date(2026, 11, 31)), true);
    assert.equal(period_off(2026, undefined, undefined, new Date(2026, 0, 1)), false);
});

test('arrows move along a row, mirrored right to left, and a row at a time', () => {
    assert.equal(arrow_step('ArrowRight', 7), 1);
    assert.equal(arrow_step('ArrowRight', 7, true), -1);
    assert.equal(arrow_step('ArrowUp', 4), -4);
    assert.equal(arrow_step('ArrowDown', 7), 7);
    assert.equal(arrow_step('Enter', 7), null);
});

test("a moment's wall-clock time in a time zone, or this machine's", () => {
    const d = new Date(Date.UTC(2026, 11, 31, 23, 30));
    assert.equal(zoned_input(d, 'UTC'), '2026-12-31T23:30');
    assert.equal(zoned_input(d, 'Pacific/Kiritimati'), '2027-01-01T13:30');
    assert.equal(zoned_input(d, 'America/Toronto'), '2026-12-31T18:30');
    assert.equal(zoned_input(new Date(Date.UTC(2026, 0, 1, 0, 5)), 'UTC'), '2026-01-01T00:05');
    const pad = (n: number) => String(n).padStart(2, '0');
    const local = `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
    assert.equal(zoned_input(d), local);
});
