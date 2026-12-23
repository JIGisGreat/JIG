/* Format String's template syntax, which prompts share (docs/graph/nodes/item-lists.md,
   docs/ai/prompts.md): `{name}`, with an optional `.attr`, `[key]`, `!r` or `:spec`, is a
   placeholder, a spec's own `{width}` too, and `{{` and `}}` are braces. The engine reads it with
   Python's `string.Formatter`. `placeholders` is the twin of `placeholders` in
   engine/jig/prompts/files.py, and engine/tests/test_prompts.py runs both over the same templates;
   the rest only edit the text. */

const NAME = /^[A-Za-z_][A-Za-z0-9_]*$/;

/** A placeholder in the text: where its name starts and ends, and where the field ends. */
export interface Placeholder {
	at:   number;
	name: string;
	end:  number;
}

/** Why Python can't read a template: a `{` inside a placeholder, one without its `}`, a
    conversion that isn't one letter, a placeholder whose name isn't a variable's (`{}`, `{0}`, a
    JSON example: `raw`, what's between its braces), or a single `}`. */
export interface TemplateProblem {
	kind: 'inside' | 'unclosed' | 'conversion' | 'name' | 'single';
	raw?: string;
}

interface Field {
	name:   string;
	spec:   string;
	specAt: number;
	end:    number;
}

/** The field whose `{` is at `i`, as Python reads it, or why it can't be read. */
function field(t: string, i: number): Field | TemplateProblem {
	let k = i + 1;
	// Its name, up to a conversion, a spec or the end; `[…]` may hold anything.
	while (k < t.length && !'}!:'.includes(t[k])) {
		if (t[k] === '{') return { kind: 'inside' };
		if (t[k] === '[') {
			k = t.indexOf(']', k);
			if (k < 0) return { kind: 'unclosed' };
		}
		k++;
	}
	if (k >= t.length) return { kind: 'unclosed' };
	const raw = t.slice(i + 1, k);
	if (t[k] === '!') {
		if (k + 2 >= t.length || !':}'.includes(t[k + 2])) return { kind: 'conversion' };
		k += 2;
	}
	let spec = '';
	let specAt = k;
	if (t[k] === ':') {
		specAt = k + 1;
		let depth = 1;
		for (k = specAt; k < t.length; k++) {
			if (t[k] === '{') depth++;
			else if (t[k] === '}' && --depth === 0) break;
		}
		if (k >= t.length) return { kind: 'unclosed' };
		spec = t.slice(specAt, k);
	}
	const name = raw.split('.')[0].split('[')[0];
	if (!NAME.test(name)) return { kind: 'name', raw };
	return { name, spec, specAt, end: k + 1 };
}

/** Each placeholder in `t`, in order, a spec's own after the field it's in (Python fills a
    spec's fields once, without looking inside theirs). A brace Python can't read is a problem;
    `lenient` reads it as a brace and goes on, for editing text that has one. */
function scan(t: string, lenient: boolean, base = 0, nested = true, why?: (p: TemplateProblem) => void): Placeholder[] | null {
	const out: Placeholder[] = [];
	let i = 0;
	while (i < t.length) {
		const c = t[i];
		if ((c === '{' || c === '}') && t[i + 1] === c) {
			i += 2;
			continue;
		}
		const f: Field | TemplateProblem | null = c === '{' ? field(t, i) : c === '}' ? { kind: 'single' } : null;
		if (f === null || 'kind' in f) {
			if (f !== null && !lenient) {
				why?.(f);
				return null;
			}
			i++;
			continue;
		}
		out.push({ at: base + i + 1, name: f.name, end: base + f.end });
		if (nested && f.spec.includes('{')) {
			const inner = scan(f.spec, lenient, base + f.specAt, false, why);
			if (!inner) return null;
			out.push(...inner);
		}
		i = f.end;
	}
	return out;
}

/** The variable names the template uses, in order, each once; null when Python can't read it
    (a lone brace, `{}`, `{0}`, a JSON example), so nothing should follow it yet. */
export function placeholders(template: string): string[] | null {
	const found = scan(template, false);
	return found && [...new Set(found.map((p) => p.name))];
}

/** Why Python can't read the template, the first thing it would stop at, or null when it can:
    the template being edited, before the engine has read it (docs/editors/prompts.md#body). */
export function templateProblem(template: string): TemplateProblem | null {
	let problem: TemplateProblem | null = null;
	scan(template, false, 0, true, (p) => (problem = p));
	return problem;
}

/** The variable names the template uses, reading braces it can't as braces. */
export const usedNames = (template: string) => new Set((scan(template, true) ?? []).map((p) => p.name));

/** The template with `{from…}` placeholders renamed to `{to…}`. */
export function renamePlaceholder(template: string, from: string, to: string): string {
	let out = '';
	let last = 0;
	for (const p of scan(template, true) ?? []) {
		if (p.name !== from) continue;
		out += template.slice(last, p.at) + to;
		last = p.at + from.length;
	}
	return out + template.slice(last);
}

/** The template with every brace that isn't part of a placeholder doubled, so it's written as
    it reads: a JSON example `{"a": 1}` becomes `{{"a": 1}}`. Placeholders and braces already
    doubled stay as they are. */
export function escapeBraces(template: string): string {
	let out = '';
	let i = 0;
	while (i < template.length) {
		const c = template[i];
		if ((c === '{' || c === '}') && template[i + 1] === c) {
			out += c + c;
			i += 2;
			continue;
		}
		const f = c === '{' ? field(template, i) : null;
		if (f !== null && !('kind' in f)) {
			out += template.slice(i, f.end);
			i = f.end;
		} else {
			out += c === '{' || c === '}' ? c + c : c;
			i += 1;
		}
	}
	return out;
}
