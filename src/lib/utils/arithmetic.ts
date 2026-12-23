/* Arithmetic typed into a number field (docs/editors/window/forms.md#number-fields), as Blender
   works out a Python expression typed into one: `5 * (2+3)`, `2^8`, `-pi/4`, `sqrt(2)`. A small
   parser, never `eval`: numbers, + - * / % and ^ (or **), parentheses, pi, e and tau, and a few
   functions. Parsed by precedence climbing with explicit stacks, so deep parentheses are fine. */

const FUNCTIONS: Record<string, (...a: number[]) => number> = {
	abs: Math.abs, sqrt: Math.sqrt, cbrt: Math.cbrt, exp: Math.exp, log: Math.log, log10: Math.log10, log2: Math.log2,
	sin: Math.sin, cos: Math.cos, tan: Math.tan, asin: Math.asin, acos: Math.acos, atan: Math.atan, atan2: Math.atan2,
	floor: Math.floor, ceil: Math.ceil, round: Math.round, trunc: Math.trunc, min: Math.min, max: Math.max,
	pow: Math.pow, radians: (d) => (d * Math.PI) / 180, degrees: (r) => (r * 180) / Math.PI
};

const CONSTANTS: Record<string, number> = { pi: Math.PI, e: Math.E, tau: 2 * Math.PI };

const BINARY: Record<string, { rank: number; right?: boolean; run: (a: number, b: number) => number }> = {
	'+': { rank: 1, run: (a, b) => a + b },
	'-': { rank: 1, run: (a, b) => a - b },
	'*': { rank: 2, run: (a, b) => a * b },
	'/': { rank: 2, run: (a, b) => a / b },
	// Python's: the sign of the divisor.
	'%': { rank: 2, run: (a, b) => a - b * Math.floor(a / b) },
	'^': { rank: 4, right: true, run: (a, b) => a ** b }
};

// A minus before a number is ranked under ^, as Python has it: -2^2 is -4.
const UNARY_RANK = 3;

type Token = { kind: 'num'; value: number } | { kind: 'name'; name: string } | { kind: 'op'; op: string };

function tokens(text: string): Token[] | null {
	const out: Token[] = [];
	const re = /\s*(?:(\d+\.?\d*(?:e[+-]?\d+)?|\.\d+(?:e[+-]?\d+)?)|([a-z_][a-z0-9_]*)|(\*\*|[-+*/%^(),]))/iy;
	let at = 0;
	while (at < text.length) {
		re.lastIndex = at;
		const m = re.exec(text);
		if (!m) return /^\s*$/.test(text.slice(at)) ? out : null;
		at = re.lastIndex;
		if (m[1] !== undefined) out.push({ kind: 'num', value: Number(m[1]) });
		else if (m[2] !== undefined) out.push({ kind: 'name', name: m[2].toLowerCase() });
		else out.push({ kind: 'op', op: m[3] === '**' ? '^' : m[3] });
	}
	return out;
}

/** The number `text` works out to, or null when it isn't arithmetic or isn't a finite number. */
export function evaluate(text: string): number | null {
	const ts = tokens(text);
	if (!ts || !ts.length) return null;
	// Shunting-yard: values, and operators waiting with what opened them.
	type Pending = { kind: 'bin'; op: string } | { kind: 'neg' } | { kind: 'open'; fn?: string; args: number };
	const values: number[] = [];
	const ops: Pending[] = [];
	const rank = (p: Pending) => (p.kind === 'bin' ? BINARY[p.op].rank : p.kind === 'neg' ? UNARY_RANK : -1);

	function apply(p: Pending): boolean {
		if (p.kind === 'neg') {
			if (!values.length) return false;
			values.push(-values.pop()!);
		} else if (p.kind === 'bin') {
			if (values.length < 2) return false;
			const b = values.pop()!, a = values.pop()!;
			values.push(BINARY[p.op].run(a, b));
		} else return false;
		return true;
	}

	// Whether a value is expected next (start, after an operator, an opening or a comma).
	let want_value = true;
	for (let i = 0; i < ts.length; i++) {
		const t = ts[i];
		if (t.kind === 'num' || t.kind === 'name') {
			if (!want_value) return null;
			if (t.kind === 'name' && FUNCTIONS[t.name]) {
				const next = ts[i + 1];
				if (!next || next.kind !== 'op' || next.op !== '(') return null;
				ops.push({ kind: 'open', fn: t.name, args: 1 });
				i++;
				continue;
			}
			const v = t.kind === 'num' ? t.value : CONSTANTS[t.name];
			if (v === undefined) return null;
			values.push(v);
			want_value = false;
		} else if (t.op === '(') {
			if (!want_value) return null;
			ops.push({ kind: 'open', args: 1 });
		} else if (t.op === ')' || t.op === ',') {
			if (want_value) return null;
			while (ops.length && ops[ops.length - 1].kind !== 'open') if (!apply(ops.pop()!)) return null;
			const open = ops[ops.length - 1];
			if (!open || open.kind !== 'open') return null;
			if (t.op === ',') {
				if (!open.fn) return null;
				open.args++;
				want_value = true;
				continue;
			}
			ops.pop();
			if (open.fn) {
				if (values.length < open.args) return null;
				const args = values.splice(values.length - open.args, open.args);
				values.push(FUNCTIONS[open.fn](...args));
			}
		} else if (want_value) {
			if (t.op === '-') ops.push({ kind: 'neg' });
			else if (t.op !== '+') return null;
		} else {
			const me = BINARY[t.op];
			while (ops.length) {
				const top = ops[ops.length - 1];
				const r = rank(top);
				if (r > me.rank || (r === me.rank && !me.right)) {
					if (!apply(ops.pop()!)) return null;
				} else break;
			}
			ops.push({ kind: 'bin', op: t.op });
			want_value = true;
		}
	}
	if (want_value) return null;
	while (ops.length) if (!apply(ops.pop()!)) return null;
	return values.length === 1 && Number.isFinite(values[0]) ? values[0] : null;
}
