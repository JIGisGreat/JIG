/* Links to documents and their headings (CHECKLIST.md#checked-by-script): every Markdown link from
   one document to another or to a heading, and every `docs/…md#heading` named in the code, whose
   document or heading isn't there. Headings get the anchors GitHub gives them, and a reference
   wrapped onto the next line is read whole. The plan (`plan/`) is a private repository of its own,
   pulled in as a folder Git ignores, so a public clone hasn't it: a link into it from a tracked
   file, or a path to it outside the guides (which name it in plain text), is reported too, and
   its own files' links are checked when it's there. Run by checks.mjs. */

import { readFileSync, existsSync, readdirSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { dirname, join, normalize } from 'node:path';

/** The repository's own files, untracked ones too; not what Git ignores (.venv, node_modules). */
const files = () =>
	execFileSync('git', ['ls-files', '--cached', '--others', '--exclude-standard'], {
		encoding: 'utf8'
	})
		.split('\n')
		.filter((f) => /\.(md|py|ts|svelte|mjs|js|css)$/.test(f) && existsSync(f));

/** The private plan's documents, when it's pulled in: Git ignores them, so they're read here. */
const PLAN = 'plan';
const planFiles = () =>
	existsSync(PLAN)
		? readdirSync(PLAN, { recursive: true })
				.map((f) => `${PLAN}/${String(f).split('\\').join('/')}`)
				.filter((f) => f.endsWith('.md') && !f.split('/').includes('.claude'))
		: [];
const inPlan = (path) => path === PLAN || path.startsWith(`${PLAN}/`);
/** A path to the plan's documents written out: its PLAN.md, its phases, its notes. */
const PLAN_PATH = /(?<![\w/.-])plan\/(?:PLAN\.md|DEVELOPMENT_NOTES\.md|phases|feedback|vision)\b/g;
/** The guides, which may name the plan in plain text, and the checks that read it when it's
 * there. */
const NAMES_PLAN = /(^|\/)CLAUDE\.md$|^scripts\/(checks|lengths)\.mjs$/;

/** Tests name documents that are only their data (the browser suite's `plan.md`): a missing one
    is theirs. */
const TESTS = /^(e2e|engine\/tests)\//;

/** A page's headings' anchors as GitHub makes them: each heading's text in lower case, links and
    markup dropped, punctuation removed and spaces made hyphens, and `-1`, `-2` added to repeats.
    The move script (doc-moves.mjs) reads them too. */
export function headingAnchors(text) {
	const seen = new Map();
	const out = new Set();
	let fence = false;
	for (const line of text.split('\n')) {
		if (line.startsWith('```')) fence = !fence;
		if (fence || !/^#{1,6} /.test(line)) continue;
		const text = line
			.replace(/^#+/, '')
			.trim()
			.replace(/<[^>]*>/g, '')
			.replace(/\[([^\]]*)\]\([^)]*\)/g, '$1')
			.replaceAll('`', '');
		const base = text.toLowerCase().replace(/[^\p{L}\p{N}_\s-]/gu, '').replace(/\s/g, '-');
		const n = seen.get(base) ?? 0;
		seen.set(base, n + 1);
		out.add(n ? `${base}-${n}` : base);
	}
	return out;
}

const anchors = (file) => headingAnchors(readFileSync(file, 'utf8'));

const cache = new Map();
/** Why `file#anchor` can't be followed, or null when it can. */
function problem(file, anchor) {
	if (!existsSync(file)) return `there's no ${file}`;
	if (!anchor) return null;
	if (!cache.has(file)) cache.set(file, anchors(file));
	return cache.get(file).has(anchor) ? null : `${file} has no heading #${anchor}`;
}

/** An anchor ending in a hyphen at the end of a line was wrapped: the next line, past a comment's
    marks, starts the rest of it. */
function whole(src, end, anchor) {
	if (!anchor?.endsWith('-') || src[end] !== '\n') return anchor;
	const next = src.slice(end + 1).split('\n', 1)[0];
	return anchor + (/^\s*(?:#|\/\/|\*|<!--)?\s*([\w-]*)/.exec(next)?.[1] ?? '');
}

/** Each link that can't be followed, as `file:line  links: why`. */
export function brokenLinks() {
	const found = [];
	const plan = new Set(planFiles());
	for (const file of [...files(), ...plan]) {
		const src = readFileSync(file, 'utf8');
		const tracked = !plan.has(file);
		const report = (at, ref, why) =>
			found.push(`${file}:${src.slice(0, at).split('\n').length}  links: ${ref}: ${why}.`);
		if (file.endsWith('.md') && tracked) {
			for (const m of src.matchAll(/\]\(<?([^)\s#>]+)/g)) {
				if (m[1].includes('://') || m[1].startsWith('/')) continue;
				if (inPlan(normalize(join(dirname(file), m[1]))))
					report(m.index, m[1], "it's in the private plan, which a public clone hasn't");
			}
		}
		if (tracked && !NAMES_PLAN.test(file)) {
			for (const m of src.matchAll(PLAN_PATH))
				report(m.index, m[0], "it's the private plan, which a public clone hasn't; a guide may name it");
		}
		if (file.endsWith('.md')) {
			for (const m of src.matchAll(/\]\(([^)\s#]*\.md)?(?:#([\w-]+))?\)/g)) {
				const [ref, path, anchor] = m;
				if ((!path && !anchor) || path?.includes('://')) continue;
				const why = problem(path ? normalize(join(dirname(file), path)) : file, anchor);
				if (why) report(m.index, ref.slice(2, -1), why);
			}
		}
		for (const m of src.matchAll(/(?<![\w/.])docs\/([\w/-]+\.md)(?:#([\w-]+))?/g)) {
			const path = `docs/${m[1]}`;
			if (TESTS.test(file) && !existsSync(path)) continue;
			const why = problem(path, whole(src, m.index + m[0].length, m[2]));
			if (why) report(m.index, m[0], why);
		}
	}
	return found;
}
