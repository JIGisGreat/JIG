/* The pseudo-language sweep's looking (docs/architecture/i18n/language.md#the-sweep): the text a
   page shows, its tooltips and labels too, and what of it is outside the pseudo-language's
   brackets. What the user made and what JIG doesn't translate may be; anything else is text left
   unwrapped. */

import type { Page } from '@playwright/test';
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';

/** What may be shown as it is (#what-isnt-translated): names, versions, ids, paths, sizes and
    the like. */
const UNTRANSLATED: RegExp[] = [
	/^(JIG|SKILL\.md|Ollama|SurrealDB|Svelte Flow|Svelte Flow attribution|Stash)$/,
	// A language's name in itself, as the Language menu gives it.
	/^(English \(Canada\)|Pseudo-language|Pseudo-language \(right to left\))$/,
	// A language tag (a site's Language shows JIG's own: qps-ploc in the pseudo-language).
	/^[a-z]{2,3}(-[A-Za-z0-9]{2,8})+$/,
	// The version, and a record's id.
	/^JIG \d[\w.+-]*$/, /^\(?v?\d[\w.+-]*\)?$/, /^[a-z_]+:[a-z0-9]+$/,
	// A path, a file's name, an address and a model's.
	/^#[0-9a-fA-F]{3,8}$/, /^~?\/\S*$/, /^[\w-]+(\.\w+)+$/, /^https?:\/\/\S+$/, /^[\w.-]+\.\w+\/\S+$/,
	// A size in the locale's units, a model's parameters and quantization.
	/^[\d.,]+\s?(B|kB|MB|GB|TB)$/, /^\d+(\.\d+)?[KMBT]$/, /^(I?Q\d\w*|bf16|f16|f32|fp8\w*)$/,
	// Programs', and the engine's machine.
	/^(Python|PyTorch|llama\.cpp|Chromium)$/, /^Linux-\S+$/,
	// SSH key types (Preferences › Connections › SSH Keys).
	/^(Ed25519|RSA \d+|ECDSA( P-\d+)?)$/
];

/** Every string the suite's defaults hold: what a fresh install has, the user's once installed. */
function defaultsText(dir: string, into = new Set<string>()): Set<string> {
	for (const name of readdirSync(dir)) {
		const path = join(dir, name);
		if (statSync(path).isDirectory()) defaultsText(path, into);
		else if (name.endsWith('.json')) strings(JSON.parse(readFileSync(path, 'utf8')), into);
	}
	return into;
}

function strings(value: unknown, into: Set<string>): void {
	const stack = [value];
	while (stack.length) {
		const v = stack.pop();
		if (typeof v === 'string') {
			into.add(v.trim());
			// A catalogue's path, shown a folder at a time.
			if (v.includes('/') && !v.includes(' /')) for (const part of v.split('/')) into.add(part.trim());
		}
		else if (v && typeof v === 'object') stack.push(...Object.values(v));
	}
}

/** Formatting's own words, in English (Canada), which the pseudo-language formats in: months,
    weekdays, a.m. and p.m., and the "at" between a date and a time. */
function formatWords(): Set<string> {
	const words = new Set(['a.m.', 'p.m.', 'AM', 'PM', 'am', 'pm', 'at']);
	for (let m = 0; m < 12; m++) {
		const d = new Date(2024, m, 1);
		for (const month of ['long', 'short'] as const) words.add(d.toLocaleString('en-CA', { month }).replace(/\.$/, ''));
	}
	for (let i = 0; i < 7; i++) {
		const d = new Date(2024, 0, 1 + i);
		for (const weekday of ['long', 'short', 'narrow'] as const) words.add(d.toLocaleString('en-CA', { weekday }).replace(/\.$/, ''));
	}
	return words;
}

/** What's left once the bracketed text is taken out: a bracket left open takes the rest, one
    closed that wasn't opened all before it, as text is split across elements. */
export function unbracketed(text: string): string {
	let s = text;
	for (let before = ''; before !== s; ) {
		before = s;
		s = s.replace(/\[[^[\]]*\]/g, ' ');
	}
	return s.replace(/\[[^\]]*$/, ' ').replace(/^[^[]*\]/, ' ');
}

export class Sweep {
	readonly allowed: Set<string>;
	private readonly format = formatWords();
	/** What was found, each text once, with where it was first seen. */
	readonly found = new Map<string, string>();

	constructor(made: string[]) {
		this.allowed = defaultsText('e2e/defaults');
		for (const m of made) this.allowed.add(m);
		// The scratch home's folders, which the File Browser shows.
		for (const part of (process.env.JIG_E2E_HOME ?? '').split('/')) if (part) this.allowed.add(part);
	}

	/** Add the engine's own text that the editor shows as it is (#what-isnt-translated): the
	    database's tables, the docs' pages, which aren't translated, and the built-in themes'
	    names and descriptions, shown as any theme's are. */
	async prepare(page: Page): Promise<void> {
		const get = async (url: string) => (await page.request.get(url)).json();
		this.names(await get('/api/database'));
		this.names(await get('/api/docs/map'));
		this.names(await get('/api/themes'));
		await this.refresh(page);
	}

	/** Add what the engine has made since: its terminals' names and shells, tasks' and
	    automations' names, the models' names and families, and the log's runs' outputs, which
	    the viewers' browsers list by name. */
	async refresh(page: Page): Promise<void> {
		const get = async (url: string) => (await page.request.get(url)).json();
		this.names(await get('/api/terminals'));
		this.names(await get('/api/tasks'));
		this.names(await get('/api/automations'));
		this.names(await get('/api/store'));
		this.names(await get('/api/log'));
	}

	/** Every name, label, title, path, description and the like in an answer. */
	private names(answer: unknown): void {
		for (const m of JSON.stringify(answer).matchAll(/"(?:name|shell|text|summary|description|family|path|label|title|covers)":"((?:[^"\\]|\\.)*)"/g)) this.allowed.add(JSON.parse(`"${m[1]}"`));
	}

	/** Whether text is all bracketed, or else made, the engine's or formatting's. A tooltip of
	    several lines, a catalogue's path and a label before a colon are looked at a part each. */
	private fine(text: string): boolean {
		const left = unbracketed(text);
		if (!/[A-Za-z]/.test(left)) return true;
		return left.split('\n').every((line) => this.partFine(line.trim()) || this.trailFine(line.trim()) || line.split(/ › |: |, /).every((part) => this.partFine(part.trim())));
	}

	/** Whether a trail (the Docs browser's "Overview › Page") is made of names allowed whole,
	    each of one or more of its parts, as a page's title can hold a comma or a › itself. */
	private trailFine(line: string): boolean {
		const parts = line.split(' › ');
		const ok = [true];
		for (let end = 1; end <= parts.length; end++) {
			ok[end] = false;
			for (let start = 0; start < end && !ok[end]; start++) ok[end] = ok[start] && this.partFine(parts.slice(start, end).join(' › '));
		}
		return parts.length > 1 && ok[parts.length];
	}

	private partFine(text: string): boolean {
		const left = text.replace(/^[·:,;\s]+|[·:,;\s]+$/g, '');
		if (!/[A-Za-z]/.test(left)) return true;
		if (this.allowed.has(left) || UNTRANSLATED.some((r) => r.test(left))) return true;
		const words = left.match(/[A-Za-z][A-Za-z.]*/g) ?? [];
		return words.every((w) => this.format.has(w) || this.format.has(w.replace(/\.$/, '')));
	}

	/** Look at what the page shows now, `where` naming it in what's found. */
	async look(page: Page, where: string): Promise<void> {
		const shown = await page.evaluate(() => {
			const out: string[] = [];
			// The user's text being edited, a terminal's, and what's marked as not translated
			// (`translate="no"`, as HTML has it: the engine's own text).
			const theirs = (el: Element) =>
				el.closest('.xterm, .cm-content, .cm-gutters, textarea, [contenteditable="true"]') || el.closest('[translate]')?.getAttribute('translate') === 'no';
			const visible = (el: Element) => el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true });
			const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
			for (let n = walker.nextNode(); n; n = walker.nextNode()) {
				const el = n.parentElement;
				const text = n.textContent?.trim();
				if (!text || !el || el.closest('script, style') || theirs(el) || !visible(el)) continue;
				out.push(text);
			}
			const ATTRIBUTES = ['aria-label', 'title', 'placeholder', 'data-tooltip', 'alt', 'aria-description'];
			for (const el of document.body.querySelectorAll(ATTRIBUTES.map((a) => `[${a}]`).join(','))) {
				if (theirs(el) || !visible(el)) continue;
				for (const a of ATTRIBUTES) {
					const v = el.getAttribute(a)?.trim();
					if (v) out.push(v);
				}
			}
			return out;
		});
		for (const text of shown) if (!this.fine(text) && !this.found.has(text)) this.found.set(text, where);
	}

	/** What was found, a line each. */
	report(): string[] {
		return [...this.found].map(([text, where]) => `${where}: ${JSON.stringify(text)}`);
	}
}
