/* What's New's entries in order (docs/editors/window/commands.md#whats-new), run by `npm run
 * test:editor`. */

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { BEFORE_NOTES, byDomain, byVersion, compareTags, dated, named, opened, place, seenAfter, seenAtStart, unseen, unseenIn, version } from './order.ts';

test("a line's test builds come before its releases, and its releases before the next line", () => {
	const tags = ['v0.10-test.1', 'v0.2.1', 'v0.1-test.8', 'v0.2-test.10', 'v0.1.0', 'v0.2-test.2', 'v0.2.0', 'v0.1-test.1'];
	assert.deepEqual([...tags].sort(compareTags), [
		'v0.1-test.1', 'v0.1-test.8', 'v0.1.0', 'v0.2-test.2', 'v0.2-test.10', 'v0.2.0', 'v0.2.1', 'v0.10-test.1'
	]);
});

test("a patch release's test builds come after the release before it", () => {
	const tags = ['v0.4.1', 'v0.5-test.1', 'v0.4.1-test.2', 'v0.4.0', 'v0.4-test.3', 'v0.4.1-test.10', 'v0.4.2-test.1'];
	assert.deepEqual([...tags].sort(compareTags), [
		'v0.4-test.3', 'v0.4.0', 'v0.4.1-test.2', 'v0.4.1-test.10', 'v0.4.1', 'v0.4.2-test.1', 'v0.5-test.1'
	]);
});

test('only tags the release scripts make are placed', () => {
	assert.deepEqual(place('v0.2-test.3'), [0, 2, 0, 0, 3]);
	assert.deepEqual(place('v1.4.2'), [1, 4, 2, 1, 0]);
	assert.deepEqual(place('v0.4.1-test.2'), [0, 4, 1, 0, 2]);
	for (const other of ['v0.2', '0.2.0', 'v0.2.0-test.1', 'v0.1-test.1-4-g622071a', '']) assert.equal(place(other), null);
});

test('what came after the one seen is new, and everything is when none was', () => {
	assert.equal(unseen('v0.2-test.1', BEFORE_NOTES), true);
	assert.equal(unseen('v0.1-test.8', BEFORE_NOTES), false);
	assert.equal(unseen('v0.1.0', BEFORE_NOTES), false);
	assert.equal(unseen('v0.1-test.1', null), true);
});

test('a new install has seen everything, a layout from before What\'s New only v0.1', () => {
	assert.equal(seenAtStart(undefined, true, 'v0.2-test.1'), 'v0.2-test.1');
	assert.equal(seenAtStart('v0.1-test.8', true, 'v0.2-test.1'), 'v0.2-test.1');
	assert.equal(seenAtStart('v0.2-test.1', false, 'v0.2-test.2'), 'v0.2-test.1');
	assert.equal(seenAtStart(undefined, false, 'v0.2-test.1'), BEFORE_NOTES);
	assert.equal(seenAtStart(3, false, 'v0.2-test.1'), BEFORE_NOTES);
});

test('closing marks the newest seen, but an install moved back a build keeps the newer one', () => {
	assert.equal(seenAfter('v0.2-test.2', 'v0.2-test.1'), 'v0.2-test.2');
	assert.equal(seenAfter('v0.2-test.2', null), 'v0.2-test.2');
	assert.equal(seenAfter('v0.2-test.1', 'v0.2-test.2'), 'v0.2-test.2');
	assert.equal(seenAfter('v0.2-test.2', 'v0.2-test.2'), 'v0.2-test.2');
});

test('a build needs its own entry, dated as a day, for the release scripts', () => {
	const text = "\t{\n\t\tid: 'v0.2-test.2',\n\t\tdate: '2026-11-20',\n\t\tsummary: ''\n\t},\n\t{\n\t\tid: 'v0.2-test.1',\n\t\tdate: 'TODO',\n";
	assert.equal(dated(text, 'v0.2-test.2'), true);
	assert.equal(dated(text, 'v0.2-test.1'), false, 'not a day');
	assert.equal(dated(text, 'v0.2-test.3'), false, 'no entry');
	assert.equal(dated(text, 'v0.2-test.'), false);
	assert.equal(dated(text.replace('v0.2-test.2', 'v0x2-test.2'), 'v0.2-test.2'), false, 'dots are dots');
	assert.equal(dated(readFileSync(new URL('./notes.ts', import.meta.url), 'utf8'), 'v0.1-test.1'), true);
});

test("a title's version and test build", () => {
	assert.deepEqual(named('v0.2-test.3'), { version: '0.2', test: 3 });
	assert.deepEqual(named('v0.2.0'), { version: '0.2.0', test: null });
	assert.deepEqual(named('v0.4.1-test.2'), { version: '0.4.1', test: 2 });
});

test('every entry is named by a tag, once, newest first, and dated but for the newest', () => {
	const text = readFileSync(new URL('./notes.ts', import.meta.url), 'utf8');
	const entries = [...text.matchAll(/^\t\tid: '([^']+)',\n(\t\tdate: '(\d{4}-\d{2}-\d{2})',)?/gm)].map((m) => ({ id: m[1], date: m[3] }));
	const ids = entries.map((e) => e.id);
	assert.ok(ids.length > 0);
	for (const id of ids) assert.notEqual(place(id), null, `${id} isn't a tag`);
	assert.deepEqual(ids, [...new Set(ids)].sort((a, b) => compareTags(b, a)));
	assert.ok(entries.slice(1).every((e) => e.date), 'only the build being made has no date');
});

test("builds are grouped by version, and in it by the release they lead to, newest first", () => {
	const note = (id: string) => ({ id, items: [id] });
	const groups = byVersion(['v0.4.0', 'v0.5-test.1', 'v0.4.1', 'v0.3-test.1', 'v0.4.1-test.1', 'v0.3.0', 'v0.3-test.2', 'v0.5-test.2'].map(note));
	assert.deepEqual(groups.map((g) => [g.version, g.releases.map((r) => [r.id, r.release?.id ?? null, r.items])]), [
		['0.5', [['v0.5-test.2', null, ['v0.5-test.2', 'v0.5-test.1']]]],
		['0.4', [['v0.4.1', 'v0.4.1', ['v0.4.1', 'v0.4.1-test.1']], ['v0.4.0', 'v0.4.0', ['v0.4.0']]]],
		['0.3', [['v0.3.0', 'v0.3.0', ['v0.3.0', 'v0.3-test.2', 'v0.3-test.1']]]]
	]);
	assert.equal(version('v0.4.1-test.2'), '0.4');
});

test("a build's items are grouped by domain in the list's order, keeping theirs within one", () => {
	const items = [{ domain: 'b', n: 1 }, { domain: 'a', n: 2 }, { domain: 'b', n: 3 }];
	assert.deepEqual(byDomain(items, ['a', 'b', 'c']), [
		{ domain: 'a', items: [{ domain: 'a', n: 2 }] }, { domain: 'b', items: [{ domain: 'b', n: 1 }, { domain: 'b', n: 3 }] }
	]);
});

test('the newest release opens by itself, and any with a build not seen yet', () => {
	const releases = byVersion(['v0.4.0', 'v0.5-test.2', 'v0.5-test.1', 'v0.4.1', 'v0.4.1-test.1'].map((id) => ({ id, items: [] }))).flatMap((v) => v.releases);
	assert.deepEqual([...opened(releases, 'v0.5-test.2')], ['v0.5-test.2']);
	assert.deepEqual([...opened(releases, 'v0.4.1-test.1')].sort(), ['v0.4.1', 'v0.5-test.2']);
	assert.equal(unseenIn(releases[1].builds, 'v0.4.1-test.1'), true);
	assert.equal(unseenIn(releases[2].builds, 'v0.4.1-test.1'), false);
	assert.deepEqual([...opened([], null)], []);
});

test("every item has one of the domains", () => {
	const text = readFileSync(new URL('./notes.ts', import.meta.url), 'utf8');
	const known = /export const DOMAINS = \[([^\]]+)\]/.exec(text)![1].match(/'[^']+'/g)!.map((d) => d.slice(1, -1));
	const items = text.split('\n').filter((l) => l.startsWith('\t\t\t{ '));
	assert.ok(items.length > 0);
	for (const l of items) assert.ok(known.includes(/^\t\t\t\{ domain: '([^']+)'/.exec(l)?.[1] ?? ''), l.slice(0, 80));
});
