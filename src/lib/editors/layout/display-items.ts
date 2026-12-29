/* The items of the components that show a list (docs/editors/layout-editor/layout-document.md):
   a Timeline's, a Link List's, an Avatar Group's, a Tag Group's, a Calendar Month's, and a Button
   Group's, a Split Button's and a Stepper's, each item an object whose fields are read by name,
   as a Repeat's are, or text, which is its first field.
   Kept without runes or the page, so it's tested beside it (display-items.test.ts). */

import { isTarget, siteLink, type SitePlace } from './site-links.ts';

/** A field's name as it's matched: case, spaces, `_` and `-` aside, so `Due Date` is `due_date`,
    and data spelled the American way too, a Colour read without its u. */
const norm = (s: string) => s.toLowerCase().replace(/[\s_-]+/g, '').replace(/colou?r/g, 'colour');

/** An item as text, for a field that isn't text. */
const text = (v: unknown): string => (v === undefined || v === null ? '' : typeof v === 'object' ? JSON.stringify(v) : String(v));

/** The fields of an item, by their matched names; text, a number or a flag is the first named. */
function reader(item: unknown, first: string): (...names: string[]) => string {
	if (item === null || typeof item !== 'object' || Array.isArray(item)) {
		const v = text(item);
		return (...names) => (names.includes(first) ? v : '');
	}
	const rec = item as Record<string, unknown>;
	const keys = new Map<string, string>();
	for (const k of Object.keys(rec)) if (!keys.has(norm(k))) keys.set(norm(k), k);
	return (...names) => {
		for (const n of names) {
			const k = keys.get(norm(n));
			if (k !== undefined && rec[k] !== undefined && rec[k] !== null) return text(rec[k]);
		}
		return '';
	};
}

const VARIANTS = ['default', 'success', 'info', 'warning', 'error'] as const;
export type ItemVariant = (typeof VARIANTS)[number];

/** A colour of the feedback ones, or the default. */
export const variantOf = (v: string): ItemVariant => (VARIANTS.includes(v.trim().toLowerCase() as ItemVariant) ? (v.trim().toLowerCase() as ItemVariant) : 'default');

export interface TimelineEntry {
	title: string;
	date?: string;
	description?: string;
	icon?: string;
	variant: ItemVariant;
}

/** A Timeline's events: Title (or Name), Date (or Time, When), Description (or Body, Text), Icon
    and Colour (or Variant, Status). */
export function timelineItems(list: unknown[]): TimelineEntry[] {
	return list.map((item) => {
		const f = reader(item, 'title');
		return {
			title: f('title', 'name'),
			date: f('date', 'time', 'when') || undefined,
			description: f('description', 'body', 'text') || undefined,
			icon: f('icon') || undefined,
			variant: variantOf(f('colour', 'variant', 'status'))
		};
	});
}

export interface LinkEntry {
	label: string;
	href: string;
	icon?: string;
	badge?: string;
	external: boolean;
	disabled?: boolean;
	current?: boolean;
}

/** A Link List's links: Label (or Title, Name), Link (or URL, Href), Icon, Badge and Current
    (the page it's on); text is an address, its own label. Each is made by `siteLink`, so one that
    isn't the web's or an email's, or on a published page the site's, is drawn, not linked. */
export function linkItems(list: unknown[], place: SitePlace | null = null): LinkEntry[] {
	return list.map((item) => {
		const f = reader(item, 'link');
		const raw = f('link', 'url', 'href', 'address');
		const { href, external } = siteLink(raw, place);
		return {
			label: f('label', 'title', 'name') || raw,
			href,
			icon: f('icon') || undefined,
			badge: f('badge', 'count') || undefined,
			external,
			// A page of a site, in the app, is drawn as a link that goes nowhere, not greyed.
			disabled: (!href && !isTarget(raw)) || undefined,
			current: f('current') === 'true' || undefined
		};
	});
}

export interface Person {
	name: string;
	picture: string;
}

/** An Avatar Group's people: Name and Picture (or Avatar, Image); text is a name. */
export function people(list: unknown[]): Person[] {
	return list.map((item) => {
		const f = reader(item, 'name');
		return { name: f('name', 'title', 'label'), picture: f('picture', 'avatar', 'image', 'src') };
	});
}

export interface TagEntry {
	text: string;
	colour: string;
}

const TAG_COLOURS = ['neutral', 'primary', 'accent', 'success', 'info', 'warning', 'error'];

/** A Tag Group's tags: Text (or Label, Name) and Colour, one of a Badge's, else `fallback`. */
export function tagItems(list: unknown[], fallback: string): TagEntry[] {
	return list
		.map((item) => {
			const f = reader(item, 'text');
			const colour = f('colour', 'variant').trim().toLowerCase();
			return { text: f('text', 'label', 'name'), colour: TAG_COLOURS.includes(colour) ? colour : fallback };
		})
		.filter((tag) => tag.text);
}

/** A Calendar Month's marked days as `YYYY-MM-DD`: each item a day's text, or Date (or Day,
    When, Start); what isn't a day is left out. */
export function markedDays(list: unknown[]): string[] {
	return list.flatMap((item) => {
		const day = /^\d{4}-\d{2}-\d{2}/.exec(reader(item, 'date')('date', 'day', 'when', 'start').trim());
		return day ? [day[0]] : [];
	});
}

export interface LabelEntry {
	label: string;
	icon?: string;
	description?: string;
}

/** A Button Group's buttons, a Split Button's menu or a Stepper's steps: Label (or Title, Name,
    Text), Icon and Description; text is a label. One with no label is left out. */
export function labelItems(list: unknown[]): LabelEntry[] {
	return list.flatMap((item) => {
		const f = reader(item, 'label');
		const label = f('label', 'title', 'name', 'text').trim();
		return label ? [{ label, icon: f('icon') || undefined, description: f('description', 'body') || undefined }] : [];
	});
}

export interface OptionEntry {
	value: string;
	label: string;
}

/** A choice control's options (Select, Multi-select, Choice, Checkboxes), or the values a list
    holds: text as it is; an object by its Value (or ID, Key) and its Label (or Title, Name,
    Text), either standing for the other, as a model list's `{value, name}` items are read, but a
    Value that's empty text kept as it is (a menu's Any, `{value: '', label: 'Any'}`). One
    with neither is left out (`left` counts them), and one whose value came before is kept once,
    as the pickers tell options apart by their values. */
export function optionItems(list: unknown[]): { options: OptionEntry[]; left: number } {
	const seen = new Set<string>();
	const options: OptionEntry[] = [];
	let left = 0;
	for (const item of list) {
		const f = reader(item, 'value');
		const obj = item !== null && typeof item === 'object' && !Array.isArray(item);
		const label = obj ? f('label', 'title', 'name', 'text').trim() : '';
		// A labelled option whose Value is empty text is that ("" for Any, a menu's), not its label.
		const blank = obj && !!label && Object.entries(item).some(([k, v]) => k.toLowerCase() === 'value' && v === '');
		const value = blank ? '' : (f('value', 'id', 'key').trim() || label).trim();
		if (!value && !blank) {
			if (item !== '' && item !== null && item !== undefined) left++;
			continue;
		}
		if (seen.has(value)) continue;
		seen.add(value);
		options.push({ value, label: label || value });
	}
	return { options, left };
}

/** A List's line for an item that's a link: an object with a Title and a Link, as a list of
    posts gives each post; null for any other. */
export function titledLink(item: unknown): { title: string; link: string } | null {
	if (item === null || typeof item !== 'object' || Array.isArray(item)) return null;
	const f = reader(item, 'title');
	const names = Object.keys(item).map(norm);
	const title = f('title');
	return title && names.includes('link') ? { title, link: f('link') } : null;
}

/** A list item as a line: text as it is, anything else as JSON. */
export const lineOf = (v: unknown): string => (typeof v === 'string' ? v : text(v));

/** A Table's rows (objects, anything else its `value`) and columns: those named, else the first
    row's fields. */
export function tableOf(list: unknown[], named: unknown[]): { columns: { key: string; label: string; format: (v: unknown) => string }[]; rows: Record<string, unknown>[] } {
	const rows = list.map((r) => (r && typeof r === 'object' && !Array.isArray(r) ? (r as Record<string, unknown>) : { value: r }));
	const keys = named.map(String);
	const cols = keys.length ? keys : Object.keys(rows[0] ?? {});
	return { columns: cols.map((k) => ({ key: k, label: k, format: text })), rows };
}
