/* `node scripts/doc-moves.mjs [--check]`: the docs' move maps applied (docs/CLAUDE.md#move-maps).
   Each JSON file in `scripts/doc-moves/` maps a page that was split or moved, and every one of its
   headings, to where it is now: `{ "docs/<page>.md": "docs/<page>/README.md",
   "docs/<page>.md#<heading>": "docs/<page>/<topic>.md#<heading>", … }`. Every
   reference to them is rewritten, in every file Git tracks or would (code comments, `doc:` keys,
   the docs' links, relative or from the repository's root, `doc:` keys in their short form too, the
   guides, the skills and the defaults, the tests) and in the private plan when it's there; then the
   old pages are deleted.

   Nothing is written unless everything can be: a map that leaves out one of its page's headings,
   names one it hasn't, or points at a page or heading that isn't there, or a reference to an
   anchor no map has, stops it, each said, and it exits 1. `--check` says so without writing. A
   map whose old page is gone, from the disk and from HEAD, was applied before and is passed over.
   */

import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { posix } from 'node:path';
import { headingAnchors } from './links.mjs';

const ROOT = posix.resolve(import.meta.dirname, '..');
process.chdir(ROOT);
const MAPS = 'scripts/doc-moves';
/** This script, whose words name a map's example. */
const SELF = 'scripts/doc-moves.mjs';
const CHECK = process.argv.includes('--check');

/** The text files a reference can be in: what Git tracks or would, then the plan's. */
const TEXT = /\.(md|py|ts|svelte|mjs|js|json|ya?ml|toml|txt|css|html)$/;
function files() {
	const tracked = execFileSync('git', ['ls-files', '--cached', '--others', '--exclude-standard'], {
		encoding: 'utf8',
		maxBuffer: 1 << 28
	}).split('\n');
	const plan = existsSync('plan')
		? readdirSync('plan', { recursive: true }).map((f) => `plan/${String(f).split('\\').join('/')}`)
		: [];
	return [...tracked, ...plan].filter(
		(f) => TEXT.test(f) && f !== SELF && !f.startsWith(`${MAPS}/`) && !f.split('/').includes('.claude') && existsSync(f)
	);
}

/** A page's text as it is, or as HEAD has it once it's deleted; null for neither. */
function pageText(path) {
	if (existsSync(path)) return readFileSync(path, 'utf8');
	try {
		return execFileSync('git', ['show', `HEAD:${path}`], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] });
	} catch {
		return null;
	}
}

const problems = [];
const say = (where, why) => problems.push(`${where}  ${why}`);

/** Every map's old pages, each with its targets by anchor ('' for the page itself). */
const moves = new Map();
for (const name of existsSync(MAPS) ? readdirSync(MAPS).filter((f) => f.endsWith('.json')).sort() : []) {
	const where = `${MAPS}/${name}`;
	let map;
	try {
		map = JSON.parse(readFileSync(where, 'utf8'));
	} catch (e) {
		say(where, `isn't JSON: ${e instanceof Error ? e.message : e}`);
		continue;
	}
	const pages = new Map();
	for (const [from, to] of Object.entries(map)) {
		const [page, anchor = ''] = from.split('#');
		if (!pages.has(page)) pages.set(page, new Map());
		pages.get(page).set(anchor, to);
	}
	for (const [page, targets] of pages) {
		if (moves.has(page)) say(where, `maps ${page}, which another map has too.`);
		const text = pageText(page);
		if (text === null) {
			console.log(`${where}: ${page} is gone, so the map was applied before; passed over.`);
			continue;
		}
		const anchors = headingAnchors(text);
		if (!targets.has('')) say(where, `leaves out ${page} itself.`);
		for (const a of anchors) if (!targets.has(a)) say(where, `leaves out ${page}#${a}.`);
		for (const a of targets.keys()) if (a && !anchors.has(a)) say(where, `names ${page}#${a}, a heading ${page} hasn't.`);
		moves.set(page, targets);
	}
}

// Every target is there, and isn't itself moved.
const targetAnchors = new Map();
for (const [page, targets] of moves) {
	for (const [anchor, to] of targets) {
		const [path, at] = to.split('#');
		const what = `${page}${anchor ? `#${anchor}` : ''} → ${to}`;
		if (moves.has(path)) { say(MAPS, `${what}: ${path} is moved too; map to where it goes.`); continue; }
		if (!existsSync(path)) { say(MAPS, `${what}: there's no ${path}.`); continue; }
		if (!targetAnchors.has(path)) targetAnchors.set(path, headingAnchors(readFileSync(path, 'utf8')));
		if (at && !targetAnchors.get(path).has(at)) say(MAPS, `${what}: ${path} has no heading #${at}.`);
	}
}

/** Where a reference to `page#anchor` goes now, or null (said) when no map has it. */
function moved(page, anchor, where) {
	const to = moves.get(page).get(anchor ?? '');
	if (to === undefined) say(where, `refers to ${page}#${anchor}, which ${MAPS} doesn't map.`);
	return to ?? null;
}

const escape = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const OLD = [...moves.keys()].map(escape).join('|');
/** `docs/…md#anchor` from the repository's root, as code and the guides write them. */
const FROM_ROOT = new RegExp(`(?<![\\w/.-])(${OLD})(?:#([\\w-]+))?`, 'g');
/** A `doc:` key naming a page as Show and Read Doc take it, without `docs/` or `.md`. */
const SHORT = new RegExp(
	`doc:(?:docs/)?(${[...moves.keys()].map((p) => escape(p.replace(/^docs\//, '').replace(/\.md$/, ''))).join('|')})(?:\\.md)?(?:#([\\w-]+))?(?![\\w/.-])`,
	'g'
);
/** A Markdown link: its words, path and anchor. */
const LINK = /\[([^\]]*)\]\(<?([^)\s#>]*\.md)(?:#([\w-]+))?>?\)/g;

/** A file's text with its references moved, and how many. */
function rewrite(file, src) {
	let count = 0;
	const at = (i) => `${file}:${src.slice(0, i).split('\n').length}`;
	let out = src;
	if (file.endsWith('.md')) {
		out = out.replace(LINK, (whole, words, path, anchor, i) => {
			if (/^[a-z]+:/i.test(path) || path.startsWith('/')) return whole;
			const page = posix.normalize(posix.join(posix.dirname(file), path));
			if (!moves.has(page)) return whole;
			const to = moved(page, anchor, at(i));
			if (to === null) return whole;
			const [newPath, newAnchor] = to.split('#');
			const href = posix.relative(posix.dirname(file), newPath) || posix.basename(newPath);
			// Words naming the old page by its path name the new one the same way.
			const named = page.endsWith(words) && (words === page || page.endsWith(`/${words}`));
			const shown = named
				? posix.join(posix.dirname(words), posix.relative(posix.dirname(page), newPath))
				: words;
			count++;
			return `[${shown}](${href}${newAnchor ? `#${newAnchor}` : ''})`;
		});
	}
	if (OLD) {
		out = out.replace(SHORT, (whole, name, anchor, i) => {
			const to = moved(`docs/${name}.md`, anchor, at(i));
			if (to === null) return whole;
			count++;
			return `doc:${to}`;
		});
		out = out.replace(FROM_ROOT, (whole, page, anchor, i) => {
			// An anchor wrapped onto the next line can't be read whole here.
			if (anchor?.endsWith('-') && out[i + whole.length] === '\n') {
				say(at(i), `${whole} is wrapped onto the next line; join it first.`);
				return whole;
			}
			const to = moved(page, anchor, at(i));
			if (to === null) return whole;
			count++;
			return to;
		});
	}
	return { out, count };
}

const changed = [];
if (moves.size) {
	for (const file of files()) {
		if (moves.has(file)) continue;
		const src = readFileSync(file, 'utf8');
		const { out, count } = rewrite(file, src);
		if (out !== src) changed.push([file, out, count]);
	}
}

if (problems.length) {
	console.error(problems.join('\n'));
	console.error(`\n${problems.length} problems; nothing written (${MAPS}, docs/CLAUDE.md#move-maps).`);
	process.exit(1);
}
const total = changed.reduce((n, [, , c]) => n + c, 0);
if (CHECK) {
	console.log(`${moves.size} pages mapped; ${total} references in ${changed.length} files would move.`);
	process.exit(0);
}
for (const [file, out] of changed) writeFileSync(file, out);
for (const page of moves.keys()) if (existsSync(page)) rmSync(page);
console.log(`${moves.size} pages moved; ${total} references in ${changed.length} files rewritten.`);
