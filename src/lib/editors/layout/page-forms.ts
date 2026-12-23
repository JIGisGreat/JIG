/* A Form on a published page (docs/library/sites/forms.md#forms): which controls inside it a page
   can send, as a plain HTML field each (./PageField.svelte), the name each is sent by, and the Form
   as the publish page describes it to the engine, which the public server checks a submission
   against. Without the page, so `npm run test:editor` runs it (./page-forms.test.ts). */

import type { LayoutComponent } from './layout-types.ts';
import { goesTo, type SitePlace } from './site-links.ts';

/** The context a Form gives what's inside it on a published page: each control's name. */
export const FORM_NAMES = Symbol('form names');

/** What a control is sent as: its kind, from its type and properties; none, it can't be. */
export function fieldKind(type: string, prop: (id: string) => unknown): string | undefined {
	switch (type) {
		case 'textfield': {
			const kind = String(prop('kind') ?? 'text');
			return kind === 'email' || kind === 'url' ? kind : 'text';
		}
		case 'textarea': return 'textarea';
		case 'number': return 'number';
		case 'slider': return 'range';
		case 'select': return 'select';
		case 'choice': return 'choice';
		case 'checkboxes': return 'checkboxes';
		case 'switch': return 'checkbox';
		case 'date': return 'date';
		case 'time': return 'time';
		case 'phone': return 'phone';
		default: return undefined;
	}
}

/** The names no field is sent by: the record's own, and the form's hidden fields. */
const OWN = new Set(['form', 'page', 'received', 'website']);

export interface PageFormField {
	name: string;
	kind: string;
	required: boolean;
	options: string[];
	min: number | null;
	max: number | null;
}

export interface PageForm {
	id: string;
	name: string;
	/** The page in the site a visitor goes to once it's sent, its address there, or a web
	    address; empty, back to this one. */
	then: string;
	fields: PageFormField[];
	/** Each field's component, by its id: its name. */
	names: Record<string, string>;
}

/** Options as a control reads them: a list, or text separated by commas (./values.ts's
    `listOf`, which needs the page). */
function optionsOf(v: unknown): string[] {
	let list: unknown = v;
	if (typeof v === 'string' && v.trim().startsWith('[')) {
		try {
			list = JSON.parse(v);
		} catch {
			list = v;
		}
	}
	const out = Array.isArray(list) ? list.map((o) => String(o)) : String(list ?? '').split(',');
	return out.map((o) => o.trim()).filter(Boolean).slice(0, 200);
}

/** A number, or none for one that's empty or isn't. */
function bound(v: unknown): number | null {
	const s = String(v ?? '').trim();
	const n = Number(s);
	return s && Number.isFinite(n) ? n : null;
}

/** The Form `form` as published: the controls inside it a page can send, in order, each named
    by its Label, made unique; those inside a Form within it are that one's. Its Then Go To, a
    page of the site kept by target, is where that page is now, from `place`, the published
    page's (./site-links.ts). */
export function pageForm(components: LayoutComponent[], form: LayoutComponent, prop: (c: LayoutComponent, id: string) => unknown, place: SitePlace | null = null): PageForm {
	const byParent = new Map<string | null, LayoutComponent[]>();
	for (const c of components) byParent.set(c.parent, [...(byParent.get(c.parent) ?? []), c]);
	const fields: PageFormField[] = [];
	const names: Record<string, string> = {};
	const taken = new Set<string>();
	const stack = [...(byParent.get(form.id) ?? [])].reverse();
	while (stack.length) {
		const c = stack.pop()!;
		if (c.type === 'form') continue;
		stack.push(...[...(byParent.get(c.id) ?? [])].reverse());
		const p = (id: string) => prop(c, id);
		const kind = fieldKind(c.type, p);
		if (!kind) continue;
		const label = String(p('label') ?? '').trim().slice(0, 90) || c.type;
		let name = label;
		for (let n = 2; taken.has(name.toLowerCase()) || OWN.has(name.toLowerCase()) || name.startsWith('_jig_'); n++) name = `${label} ${n}`;
		taken.add(name.toLowerCase());
		names[c.id] = name;
		const choices = kind === 'select' || kind === 'choice' || kind === 'checkboxes';
		fields.push({
			name,
			kind,
			required: kind !== 'range' && !!p('required'),
			options: choices ? optionsOf(p('options')) : [],
			min: kind === 'number' || kind === 'range' ? bound(p('min')) : null,
			max: kind === 'number' || kind === 'range' ? bound(p('max')) : null
		});
		if (fields.length >= 50) break;
	}
	return {
		id: form.id,
		name: String(prop(form, 'name') ?? '').trim() || 'Form',
		then: goesTo(prop(form, 'then'), place),
		fields,
		names
	};
}
