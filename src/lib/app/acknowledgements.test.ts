/* About's acknowledgements (`acknowledgements.ts`) name every runtime package the editor declares
   and every one the engine's lock installs, so a package added to either isn't left out; the
   editor's build checks the packages it bundles (vite.config.ts). Run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { ACKNOWLEDGEMENTS, ACKNOWLEDGED_PACKAGES, GROUP_TITLES } from './acknowledgements.ts';

type Requirement = { name: string; extras: string[] };

/** The packages `engine/uv.lock` installs for the engine to run: walked from `jig`'s dependencies
    with the extras each asks for, on every platform, its dev group left out. */
function engineRuntime(): Set<string> {
	const lock = readFileSync('engine/uv.lock', 'utf8');
	const packages = new Map<string, Map<string, Requirement[]>>();
	for (const block of lock.split(/^\[\[package\]\]$/m).slice(1)) {
		const lists = new Map<string, Requirement[]>();
		let list: Requirement[] | null = null;
		let optional = false;
		for (const line of block.split('\n')) {
			let m: RegExpMatchArray | null;
			if (line.startsWith('dependencies = [')) lists.set('', (list = []));
			else if (line.startsWith('[')) { optional = line === '[package.optional-dependencies]'; list = null; }
			else if (optional && (m = line.match(/^([\w-]+) = \[/))) lists.set(m[1], (list = []));
			else if (line === ']') list = null;
			else if (list && (m = line.match(/^\s*\{ name = "([^"]+)"(?:, extra = \[([^\]]*)\])?/)))
				list.push({ name: m[1], extras: [...(m[2] ?? '').matchAll(/"([^"]+)"/g)].map((x) => x[1]) });
		}
		packages.set(block.match(/^name = "([^"]+)"/m)![1], lists);
	}
	const seen = new Set<string>();
	const names = new Set<string>();
	const stack: Requirement[] = [{ name: 'jig', extras: [] }];
	while (stack.length) {
		const r = stack.pop()!;
		const key = `${r.name}[${r.extras.join(',')}]`;
		if (seen.has(key)) continue;
		seen.add(key);
		names.add(r.name);
		const lists = packages.get(r.name);
		assert.ok(lists, `${r.name} is in the lock`);
		stack.push(...(lists.get('') ?? []), ...r.extras.flatMap((e) => lists.get(e) ?? []));
	}
	names.delete('jig');
	return names;
}

test('every runtime dependency of package.json is acknowledged', () => {
	const pkg = JSON.parse(readFileSync('package.json', 'utf8'));
	const missing = Object.keys(pkg.dependencies).filter((name) => !ACKNOWLEDGED_PACKAGES.has(name));
	assert.deepEqual(missing, []);
});

test('every package the engine runs with is acknowledged, its dependencies’ too', () => {
	const names = engineRuntime();
	assert.ok(names.size > 80 && names.has('fastapi') && names.has('httptools'), 'the lock was read');
	const missing = [...names].filter((name) => !ACKNOWLEDGED_PACKAGES.has(name)).sort();
	assert.deepEqual(missing, []);
});

test('each entry has a name, a licence and a link, once', () => {
	const seen = new Set<string>();
	for (const group of ACKNOWLEDGEMENTS) {
		for (const e of [...group.entries, ...(group.uses ?? [])]) {
			assert.ok(e.name && e.licence, `${e.name} has a licence`);
			assert.match(e.url, /^https:\/\//, `${e.name} links over https`);
			assert.ok(!seen.has(e.name), `${e.name} is listed once`);
			seen.add(e.name);
		}
	}
});

test('About translates the same titles the README has', () => {
	const about = readFileSync('src/lib/app/AboutDialog.svelte', 'utf8');
	for (const group of ACKNOWLEDGEMENTS) {
		const titles = GROUP_TITLES[group.id];
		assert.ok(about.includes(`t('${titles.title}')`), `About has ${titles.title}`);
		assert.equal(!!group.uses, !!titles.uses, `${group.id}'s compact list has a title`);
		if (titles.uses) assert.ok(about.includes(`t('${titles.uses} ({n})'`), `About has ${titles.uses}`);
	}
});
