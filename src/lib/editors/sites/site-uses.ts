/* What a site uses that's being deleted (docs/library/sites/building-a-site.md#what-a-site-uses): a
   template its Pages, posts, tags or index are drawn in, a Web Template another is Drawn In, its
   theme, a Page it has published. Deleting one asks first, naming what uses it, then takes it out
   of them in the same undo step: a site falls back to no template or no theme, a template another
   was drawn in leaves it drawn alone, and a published Page is unpublished. */

import { askFirst } from '#lib/app/asking.svelte.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';
import { listOf } from '#lib/utils/list.ts';
import { layouts, updateLayout } from '../layout/layouts.svelte.ts';
import { sites, unpublishPage, updateSite, type SiteFields, type SiteInfo } from './sites.svelte.ts';

/** One use: what it is in words, and what takes the deleted thing out of it. */
export interface Use {
	says: string;
	clear: () => Promise<unknown>;
}

/** A site's own fields that name a template, each said as the site's. */
const OWN: [keyof SiteFields & keyof SiteInfo, (site: string) => string][] = [
	['page_template', (site) => t('“{site}”’s Page Template', { site })],
	['template', (site) => t('“{site}”’s Post Template', { site })],
	['tag_template', (site) => t('“{site}”’s Tag Template', { site })],
	['index_template', (site) => t('“{site}”’s Index Template', { site })]
];

/** Every use of these keys (layouts or themes), by the sites and layouts the editor has. */
export function usesOf(keys: Iterable<string>): Use[] {
	const going = new Set(keys);
	const uses: Use[] = [];
	for (const s of sites.list) {
		const changes: SiteFields = {};
		const says: string[] = [];
		for (const [field, words] of OWN) {
			if (going.has(s[field] as string)) {
				(changes as Record<string, unknown>)[field] = null;
				says.push(words(s.name));
			}
		}
		if (s.theme && going.has(s.theme)) {
			changes.theme = null;
			says.push(t('“{site}”’s theme', { site: s.name }));
		}
		const types = s.post_types ?? [];
		if (types.some((k) => going.has(k.template ?? '') || going.has(k.index_template ?? ''))) {
			changes.post_types = types.map((k) => ({ ...k, template: going.has(k.template ?? '') ? null : k.template, index_template: going.has(k.index_template ?? '') ? null : k.index_template }));
			for (const k of types.filter((k) => going.has(k.template ?? '') || going.has(k.index_template ?? ''))) says.push(t('“{site}”’s {type}', { site: s.name, type: k.name }));
		}
		const tags = s.tag_templates ?? [];
		if (tags.some((k) => going.has(k.template ?? '') || going.has(k.post_template ?? ''))) {
			changes.tag_templates = tags.map((k) => ({ ...k, template: going.has(k.template ?? '') ? null : k.template, post_template: going.has(k.post_template ?? '') ? null : k.post_template }));
			for (const k of tags.filter((k) => going.has(k.template ?? '') || going.has(k.post_template ?? ''))) says.push(t('“{site}”’s tag {tag}', { site: s.name, tag: k.tag }));
		}
		if (says.length) uses.push({ says: listOf(says), clear: () => updateSite(s, changes, t('Change Site')) });
		// Its own Pages published from a layout that's going: unpublished.
		for (const p of s.pages) {
			if (!going.has(p.layout) || p.post || p.tag || p.index || p.elsewhere) continue;
			uses.push({ says: t('the page at {address} in “{site}”', { address: p.address, site: s.name }), clear: () => unpublishPage(s, p, p.address) });
		}
	}
	// Pages and Web Templates drawn in a template that's going: drawn alone.
	for (const w of layouts.list) {
		if (going.has(w.key) || !w.template || !going.has(w.template)) continue;
		uses.push({ says: t('“{name}”, drawn in it', { name: w.name }), clear: () => updateLayout(w, { template: null }, t('Change Layout')) });
	}
	return uses;
}

/** Asked first when what's going is in use: its uses, or null for Cancel. `name` is the one thing
    deleted, or none for several. */
export async function askInUse(keys: string[], name?: string): Promise<Use[] | null> {
	const uses = usesOf(keys);
	if (!uses.length) return uses;
	const used = listOf(uses.map((u) => u.says));
	const ok = await askFirst({
		title: name ? t('“{name}” is in use. Delete it anyway?', { name }) : t('Some of them are in use. Delete them anyway?'),
		description: t('It’s used by {uses}. Deleting takes it out of them, which Undo puts back with it: a site falls back to no template or no theme, a template drawn in it is drawn alone, and a published page is unpublished.', { uses: used }),
		label: t('Delete'),
		danger: true
	});
	return ok ? uses : null;
}

/** Take what's going out of its uses, started at once, so each joins the `together` call it's
    made in; what deletes waits for it, so Undo makes the thing again before it's used again. */
export const clearing = (uses: Use[]): Promise<unknown> => Promise.all(uses.map((u) => u.clear()));

/** Delete something once its uses, asked about, are cleared: one undo step named `name`. False
    for Cancel or a refusal. `del` is given what to wait for before it deletes. */
export async function deleteUsed(keys: string[], label: string, name: string, del: (first?: Promise<unknown>) => Promise<boolean>): Promise<boolean> {
	const uses = await askInUse(keys, label);
	if (!uses) return false;
	if (!uses.length) return del();
	let done = false;
	await history.together(name, () => {
		const first = clearing(uses);
		return Promise.all([first, del(first).then((d) => (done = d))]);
	});
	return done;
}
