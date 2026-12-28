/* Length (CLAUDE.md#length): code files, paragraphs, table entries, doc sections and docs pages
   past their limits, and commit subjects past 90 characters (aimed at about 72). Many are past them
   already, so `npm run check` warns only about what the branch made longer (since its version
   branch, uncommitted work too) and never fails on length; `node scripts/lengths.mjs` lists
   everything past the limits, the list to work through. */

import { readFileSync, globSync } from 'node:fs';
import { execFileSync } from 'node:child_process';

const CODE = [
	'src/**/*.{ts,js,svelte,css}',
	'e2e/**/*.ts',
	'scripts/**/*.mjs',
	'engine/jig/**/*.py',
	'engine/tests/**/*.py'
];
/** A node pack's modules are smaller (engine/jig/nodes/CLAUDE.md). */
const PACK = /^engine\/jig\/nodes\/[^/]+\/.+\.py$/;
const LINES = 400;
const PACK_LINES = 300;

/** Data tables, kept whole past the limit so each reads in one place (CLAUDE.md#length). */
const TABLES = {
	// Every capability with its endpoints and nodes, which a test checks is complete.
	'engine/jig/operations/parity.py': 'the parity table',
	// As Blender keeps its add menus together, apart from the nodes.
	'engine/jig/nodes/menu.py': 'the Add menu',
	// Each editor type with its view options, hints and keymap, as Blender's keymap is one table.
	'src/lib/app/editors.ts': 'the editor types',
	// Each family's networks pinned as their makers' repositories have them, so the worker never
	// asks a hub.
	'engine/jig/runtimes/pytorch/serving/configs.py': 'the pinned configurations',
	// Every build's entry in What's New, newest first, as a changelog is one file.
	'src/lib/app/whats-new/notes.ts': 'What’s New’s entries'
};

/** The plan, the guides and the docs; the notes and the vision are records, read as written. The
    plan is a private repository pulled in as `plan/`, which Git here ignores: it's listed when
    it's there, but a branch's changes to it aren't this repository's, so `npm run check` skips it.
    */
const PROSE = [
	'docs/**/*.md',
	'*.md',
	'src/**/CLAUDE.md',
	'engine/**/CLAUDE.md',
	'e2e/*.md',
	'plan/*.md',
	'plan/phases/*.md',
	'scripts/CHECKLIST.md',
	'scripts/perf/*.md'
];
/** Phases 1 to 5, whose finished rows are kept as written: they came before the limits, and their
    detail is in their commits (the E64 row). */
const PAST_PHASES = /^plan\/phases\/0[1-5]-/;
const WORDS = { paragraph: 150, 'table entry': 100, section: 800, page: 3000 };
/** A page of the docs, which is read whole (docs/CLAUDE.md#a-page-or-a-folder); not their guide. */
const DOC_PAGE = /^docs\/(?!(.*\/)?CLAUDE\.md$).+\.md$/;
const SUBJECT = 90;

const words = (s) => s.split(/\s+/).filter(Boolean).length;

/** Paragraphs (a line, as the docs write them, or a list item), table cells and sections (their
    text outside tables, whose entries are measured one by one), with the lines each covers. */
function prose(src, past = false) {
	const items = [];
	let section = { kind: 'section', line: 1, end: 1, words: 0 };
	let code = false;
	src.split('\n').forEach((l, i) => {
		const line = i + 1;
		if (l.startsWith('```')) code = !code;
		if (!code && /^#{1,6} /.test(l)) {
			items.push(section);
			section = { kind: 'section', line, end: line, words: 0 };
			return;
		}
		section.end = line;
		if (!l.startsWith('|')) section.words += words(l);
		if (code || !words(l)) return;
		if (l.startsWith('|')) {
			if (/^\|[-|: ]+\|$/.test(l) || (past && l.includes('✅'))) return;
			for (const cell of l.split(/(?<!\\)\|/))
				items.push({ kind: 'table entry', line, end: line, words: words(cell) });
		} else items.push({ kind: 'paragraph', line, end: line, words: words(l) });
	});
	items.push(section);
	return items.filter((it) => it.words > WORDS[it.kind]);
}

/** A docs page's words outside its tables and code, past the page limit, as one item. */
function page(src) {
	let code = false;
	let n = 0;
	const lines = src.split('\n');
	for (const l of lines) {
		if (l.startsWith('```')) code = !code;
		else if (!code && !l.startsWith('|')) n += words(l);
	}
	return n > WORDS.page ? [{ kind: 'page', line: 1, end: lines.length, words: n }] : [];
}

const lineCount = (src) => src.split('\n').length - (src.endsWith('\n') ? 1 : 0);
const codeLimit = (file) => (PACK.test(file) ? PACK_LINES : LINES);

const git = (...args) =>
	// A branch's diff can be big (the translation template's), past the default megabyte.
	execFileSync('git', args, { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], maxBuffer: 1 << 30 });

/** The branch this one merges into: main for a version branch, otherwise the version it came off. */
function base() {
	// Branches by full name, and refs/heads/ to git, so a tag named as a branch isn't taken for it (B74).
	const head = git('branch', '--show-current').trim();
	const versions = git('branch', '--format=%(refname:lstrip=2)')
		.split('\n')
		.filter((b) => /^v\d+(\.\d+)*[a-z]?$/.test(b));
	if (head === 'main') return null;
	if (versions.includes(head) || !versions.length) return 'main';
	// A version from the history before the public one shares no commit with this branch.
	const behind = (v) => {
		try {
			return +git('rev-list', '--count', `${git('merge-base', 'HEAD', `refs/heads/${v}`).trim()}..HEAD`);
		} catch {
			return Infinity;
		}
	};
	return versions.sort((a, b) => behind(a) - behind(b))[0];
}

/** A line as compared for moves: its words, without the spacing around them. */
const norm = (l) => l.trim().replace(/\s+/g, ' ');

/** Lines added since the merge base, uncommitted and new files included: file → lines, with each
    file's growth in lines. A renamed file is followed, and a line whose words were removed
    elsewhere in the diff was moved, not added (H14's plan rows, moved to the phases' files). */
function changes(from) {
	const added = new Map();
	const growth = new Map();
	const mb = git('merge-base', 'HEAD', `refs/heads/${from}`).trim();
	// -z gives a rename as its two paths, where the plain form writes `{a => b}`.
	const rows = git('diff', '-M', '--numstat', '-z', mb).split('\0');
	for (let i = 0; i < rows.length - 1; i++) {
		const [plus, minus, path] = rows[i].split('\t');
		const file = path === '' ? rows[(i += 2)] : path;
		growth.set(file, +plus - +minus);
	}
	const removed = new Set();
	const lines = [];
	let file = null;
	let at = 0;
	for (const l of git('diff', '-M', '-U0', '--no-color', mb).split('\n')) {
		const m = /^@@ [^+]*\+(\d+)(?:,\d+)? @@/.exec(l);
		if (l.startsWith('+++ ')) file = l.startsWith('+++ b/') ? l.slice(6) : null;
		else if (l.startsWith('--- ')) continue;
		else if (m) at = +m[1];
		else if (l.startsWith('-')) removed.add(norm(l.slice(1)));
		else if (l.startsWith('+') && file) lines.push([file, at++, norm(l.slice(1))]);
	}
	for (const f of git('ls-files', '--others', '--exclude-standard').split('\n').filter(Boolean)) {
		growth.set(f, Infinity);
		try {
			readFileSync(f, 'utf8').split('\n').forEach((l, i) => lines.push([f, i + 1, norm(l)]));
		} catch { /* unreadable: no prose to check */ }
	}
	for (const [f, n, text] of lines) {
		if (!added.has(f)) added.set(f, new Set());
		if (!text || !removed.has(text)) added.get(f).add(n);
	}
	return {
		added,
		growth,
		subjects: git('log', '--format=%h %s', `${mb}..HEAD`).split('\n').filter(Boolean)
	};
}

/** Everything past the limits, or, given the branch's changes, only what it made longer. */
export function lengths(changed) {
	const found = [];
	for (const file of globSync(CODE).sort()) {
		if (TABLES[file]) continue;
		const n = lineCount(readFileSync(file, 'utf8'));
		if (n > codeLimit(file) && (!changed || changed.growth.get(file) > 0))
			found.push(`${file}  length: ${n} lines, past ${codeLimit(file)}; split it by job.`);
	}
	for (const file of globSync(PROSE).sort()) {
		const lines = changed?.added.get(file);
		if (changed && !lines?.size) continue;
		const src = readFileSync(file, 'utf8');
		const items = [...prose(src, PAST_PHASES.test(file)), ...(DOC_PAGE.test(file) ? page(src) : [])];
		for (const it of items) {
			if (lines && ![...lines].some((n) => n >= it.line && n <= it.end)) continue;
			// A page is warned about only once the branch has made it longer.
			if (changed && it.kind === 'page' && !(changed.growth.get(file) > 0)) continue;
			found.push(
				`${file}:${it.line}  length: a ${it.kind} of ${it.words} words, past ${WORDS[it.kind]}.`
			);
		}
	}
	for (const s of changed?.subjects ?? []) {
		const subject = s.slice(s.indexOf(' ') + 1);
		if (subject.length > SUBJECT)
			found.push(
				`${s.slice(0, s.indexOf(' '))}  length: a commit subject of ${subject.length} characters, past ${SUBJECT}; the detail goes in the body.`
			);
	}
	return found;
}

/** What this branch made longer, for `npm run check`; nothing outside a repository, and a
    line saying so if the branch can't be read, rather than nothing. */
export function branchLengths() {
	try {
		git('rev-parse', '--is-inside-work-tree');
	} catch {
		return [];
	}
	try {
		const from = base();
		return from ? lengths(changes(from)) : [];
	} catch (e) {
		return [`scripts/lengths.mjs  length: the branch couldn't be checked (${e instanceof Error ? e.message.split('\n')[0] : e}).`];
	}
}

if (import.meta.url === `file://${process.argv[1]}`) {
	const found = lengths(null);
	console.log(found.join('\n'));
	console.log(`\n${found.length} past the length limits (scripts/lengths.mjs)`);
}
