/* What's wrong with what's typed in a widget's control
   (docs/editors/layout-editor/components/controls.md#checking-whats-typed): what its kind and properties
   imply, and Required. For the user, so a widget's events wait for what they read to be right;
   never for safety, which stays where values are used. Without the page or the language, so `npm
   run test:editor` runs it (./checks.test.ts); the words are ./WidgetControl.svelte's. */

/** The controls that take Required: those that can hold nothing. */
export const REQUIRES = new Set([
	'textfield', 'textarea', 'password', 'code', 'phone', 'counter', 'rating', 'switch', 'checkboxes', 'choice',
	'select', 'multiselect', 'tags', 'date', 'time', 'calendar', 'imagefield', 'filefield'
]);

/** What's wrong, by its kind: `n` is a bound or a length. */
export type Problem =
	| { kind: 'required' | 'email' | 'url' | 'integer' | 'date' | 'time' | 'phone' | 'colour' | 'digits' | 'letters' }
	| { kind: 'min' | 'max' | 'length'; n: number };

const EMAIL = /^[^\s@]+@[^\s@.]+(\.[^\s@.]+)+$/;
const DAY = /^(\d{4})-(\d{2})-(\d{2})$/;
const TIME = /^([01]\d|2[0-3]):[0-5]\d$/;
const PHONE = /^\+[1-9]\d{6,14}$/;
const HEX = /^#([0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})$/i;

const blank = (v: unknown) =>
	v === undefined || v === null || v === false || (typeof v === 'string' && !v.trim()) || (Array.isArray(v) && !v.length);

/** A Min or Max typed as text: a number, or none when empty. */
function bound(v: unknown): number | undefined {
	const s = String(v ?? '').trim();
	const n = Number(s);
	return s && Number.isFinite(n) ? n : undefined;
}

/** A web address, `http://` or `https://` or none (`example.com/page`), its host named. */
function isUrl(s: string): boolean {
	try {
		const u = new URL(/^[a-z][a-z\d+.-]*:(?!\d)/i.test(s) ? s : `https://${s}`);
		return /^https?:$/.test(u.protocol) && (u.hostname.includes('.') || u.hostname === 'localhost');
	} catch {
		return false;
	}
}

function isDay(s: string): boolean {
	const m = DAY.exec(s);
	if (!m) return false;
	const d = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3])));
	return d.getUTCMonth() === Number(m[2]) - 1 && d.getUTCDate() === Number(m[3]);
}

/** What's wrong with a control's value, given its type and properties (`prop`), or nothing. */
export function problem(type: string, prop: (id: string) => unknown, value: unknown): Problem | undefined {
	// A Counter's or a Rating's nothing is none, or no stars.
	const none = blank(value) || (type === 'rating' && !Number(value));
	if (none) return REQUIRES.has(type) && prop('required') ? { kind: 'required' } : undefined;
	const s = typeof value === 'string' ? value.trim() : '';
	switch (type) {
		case 'textfield': {
			const kind = String(prop('kind') ?? '');
			if (kind === 'email' && !EMAIL.test(s)) return { kind: 'email' };
			if (kind === 'url' && !isUrl(s)) return { kind: 'url' };
			return undefined;
		}
		case 'number':
		case 'counter': {
			const n = Number(value);
			if (!Number.isFinite(n)) return { kind: 'integer' };
			const min = bound(prop('min'));
			const max = bound(prop('max'));
			if (min !== undefined && n < min) return { kind: 'min', n: min };
			if (max !== undefined && n > max) return { kind: 'max', n: max };
			if ((type === 'counter' || prop('integer')) && !Number.isInteger(n)) return { kind: 'integer' };
			return undefined;
		}
		case 'date':
		case 'calendar':
			return isDay(s) ? undefined : { kind: 'date' };
		case 'time':
			return TIME.test(s) ? undefined : { kind: 'time' };
		case 'phone':
			return PHONE.test(s.replace(/[\s().-]/g, '')) ? undefined : { kind: 'phone' };
		case 'colour':
			return HEX.test(s) ? undefined : { kind: 'colour' };
		case 'code': {
			const length = Math.max(2, Math.min(12, Number(prop('length')) || 6));
			if (s.length !== length) return { kind: 'length', n: length };
			if (prop('kind') === 'alphanumeric') return /^[a-z\d]+$/i.test(s) ? undefined : { kind: 'letters' };
			return /^\d+$/.test(s) ? undefined : { kind: 'digits' };
		}
		default:
			return undefined;
	}
}
