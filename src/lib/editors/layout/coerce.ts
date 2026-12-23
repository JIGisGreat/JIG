/* A value made a number, a whole number, a yes or no or text as the engine's `coerce()` makes one for a
   socket (`engine/jig/coercion.py`), Python's `float`, `int` and `bool` as they read JSON's values:
   held to it by the cases both read (`coerce-cases.json`, `engine/tests/test_coercion_twin.py`).
   What the engine can't convert is given back as it was, as there. No runes, so `npm run
   test:editor` runs it (`coerce.test.ts`). */

/** Digits with single underscores between them, as Python reads a number's. */
const DIGITS = String.raw`\d(?:_?\d)*`;
const FLOAT = new RegExp(String.raw`^[+-]?(?:(?:${DIGITS}(?:\.(?:${DIGITS})?)?|\.${DIGITS})(?:[eE][+-]?${DIGITS})?|inf(?:inity)?|nan)$`, 'i');
const INT = new RegExp(String.raw`^[+-]?${DIGITS}$`);

/** Python's `float()`: a number, `true` as 1; text of a number (`1_000`, `1e3`, `inf`, `nan`),
    spaces around it aside, but not `0x10`; anything else isn't one. */
function toFloat(v: unknown): number | undefined {
	if (typeof v === 'number') return v;
	if (typeof v === 'boolean') return v ? 1 : 0;
	if (typeof v !== 'string') return undefined;
	const s = v.trim();
	if (!FLOAT.test(s)) return undefined;
	const word = s.replace(/^[+-]/, '').toLowerCase();
	if (word.startsWith('inf')) return s.startsWith('-') ? -Infinity : Infinity;
	if (word === 'nan') return NaN;
	return Number(s.replaceAll('_', ''));
}

/** Python's `int()`: a number cut to its whole part (never NaN or infinity), `true` as 1, text of
    a whole number. */
function toInt(v: unknown): number | undefined {
	if (typeof v === 'number') return Number.isFinite(v) ? Math.trunc(v) : undefined;
	if (typeof v === 'boolean') return v ? 1 : 0;
	if (typeof v !== 'string' || !INT.test(v.trim())) return undefined;
	return Number(v.trim().replaceAll('_', ''));
}

/** A value as a yes or no: a word for one (`yes`, `on`, `true`, `1`), and otherwise Python's
    `bool`: an empty list or object, 0 and nothing are no, NaN yes. */
export function toBool(v: unknown): boolean {
	if (typeof v === 'string') return ['true', 'on', 'yes', '1'].includes(v.trim().toLowerCase());
	if (typeof v === 'number') return v !== 0;
	if (Array.isArray(v)) return v.length > 0;
	if (v && typeof v === 'object') return Object.keys(v).length > 0;
	return Boolean(v);
}

/** A number as Python writes one: a whole number below 1e16 as an `int`, which JSON can't tell
    from a float (`2.0` comes as 2, written `2`, where a run's float would be `2.0`); other numbers
    as a float's `repr`, the fewest digits that read back, in exponent form below 1e-4 or from 1e16
    (`1e-05`, `1e+16`). */
function numberText(n: number): string {
	if (Number.isNaN(n)) return 'nan';
	if (!Number.isFinite(n)) return n > 0 ? 'inf' : '-inf';
	if (Number.isInteger(n) && Math.abs(n) < 1e16) return String(n);
	const [mantissa, exp] = n.toExponential().split('e');
	const e = Number(exp);
	if (e < -4 || e >= 16) return `${mantissa}e${e < 0 ? '-' : '+'}${String(Math.abs(e)).padStart(2, '0')}`;
	const digits = mantissa.replace(/^-/, '').replace('.', '');
	const sign = n < 0 ? '-' : '';
	if (e < 0) return `${sign}0.${'0'.repeat(-e - 1)}${digits}`;
	const whole = digits.slice(0, e + 1).padEnd(e + 1, '0');
	return `${sign}${whole}.${digits.slice(e + 1) || '0'}`;
}

/** Text as Python's `repr` quotes it: in single quotes unless it has one and no double, with
    backslashes, the quote, line breaks, tabs and other control characters escaped. */
function quoted(s: string): string {
	const q = s.includes("'") && !s.includes('"') ? '"' : "'";
	const NAMED: Record<string, string> = { '\\': '\\\\', '\n': '\\n', '\r': '\\r', '\t': '\\t' };
	let out = '';
	for (const ch of s) {
		const code = ch.codePointAt(0)!;
		if (NAMED[ch]) out += NAMED[ch];
		else if (ch === q) out += `\\${q}`;
		else if (code < 0x20 || (code >= 0x7f && code < 0xa0)) out += `\\x${code.toString(16).padStart(2, '0')}`;
		else out += ch;
	}
	return q + out + q;
}

/** A value inside a list or an object, as Python's `repr` writes it. */
function repr(v: unknown): string {
	return typeof v === 'string' ? quoted(v) : toText(v);
}

/** A value as text, as Python's `str()` makes it, which the engine's `coerce()` uses for a text
    socket: `True`, `None`, a number as above, and a list or an object as Python writes one
    (`['a', 1]`, `{'k': True}`), not as JSON. */
export function toText(v: unknown): string {
	if (typeof v === 'string') return v;
	if (v === null || v === undefined) return 'None';
	if (typeof v === 'boolean') return v ? 'True' : 'False';
	if (typeof v === 'number') return numberText(v);
	if (Array.isArray(v)) return `[${v.map(repr).join(', ')}]`;
	if (typeof v === 'object') return `{${Object.entries(v).map(([k, x]) => `${quoted(k)}: ${repr(x)}`).join(', ')}}`;
	return String(v);
}

/** Types the engine converts to with `str()`. */
const TEXT = new Set(['string', 'enum', 'model']);

/** `v` as a `float`, `int`, `bool` or text socket's value, as the engine's `coerce()` makes it;
    given back as it was when it can't be one, or for another type. */
export function coerced(v: unknown, type: string): unknown {
	if (v === undefined || v === null) return v;
	if (type === 'float') return toFloat(v) ?? v;
	if (type === 'int') return toInt(v) ?? v;
	if (type === 'bool') return toBool(v);
	if (TEXT.has(type)) return toText(v);
	return v;
}
