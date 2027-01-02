/* A Page's and a post's translations in the Sites editor (docs/library/sites/languages.md), New
   Translation and Set Translation, each an undo step. */

import { history } from '#lib/app/undo.svelte.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';
import { recordUrl, tagged, type DbRecord } from '../database/database.svelte.ts';
import type { LayoutInfo } from '../layout/layout-types.ts';
import { layoutDocument } from '../layout/layouts.svelte.ts';
import { findSite, pageSite, refresh, siteAct, siteCall, type SiteInfo } from './sites.svelte.ts';

const at = (id: string, more: string) => `/api/sites/${encodeURIComponent(id)}${more}`;

/** What New Translation made: what it is, its Page's key or its post's id, and its address. */
export interface Translated { target: string; layout?: string; post?: string; language: string; of: string; address: string }

const setTranslationCall = (s: SiteInfo, target: string, language: string, of: string, quiet = false) =>
	siteAct<Translated>('POST', at(s.id, '/translations/set'), { target, language, of }, quiet);

/** A Page's or a post's translation in another of the site's languages, a copy to translate, a
    draft (docs/library/sites/languages.md#translations); undoing takes it out of the site and
    deletes it, redoing makes it again with the same id, so later steps still name it. */
export async function newTranslation(s: SiteInfo, of: string, language: string): Promise<Translated | null> {
	const made = await siteCall<Translated>('POST', at(s.id, '/translations/new'), { of, language });
	if (!made) return null;
	await refresh(s.id);
	let again: () => Promise<void> = async () => {};
	history.push({
		name: t('New Translation'),
		undo: async () => {
			again = made.layout ? await deletePageCopy(s, made) : await deletePostCopy(s, made);
			await refresh(s.id);
		},
		redo: async () => {
			await again();
			await refresh(s.id);
		}
	});
	return made;
}

/** New Translation's Page taken out of the site and deleted; what makes it again as it was: its
    layout with the same id, a draft of the site, its language and original, address, parent and
    Order. */
async function deletePageCopy(s: SiteInfo, made: Translated): Promise<() => Promise<void>> {
	const layout = made.layout!;
	const id = encodeURIComponent(layout.replace(/^layout:/, ''));
	const now = findSite(s.key);
	const address = now?.drafts.find((d) => d.layout === layout)?.address ?? made.address;
	const parent = now?.parents?.[layout] ?? '';
	const order = now?.order?.[layout] ?? 0;
	const doc = await siteCall<LayoutInfo>('GET', `/api/layouts/${id}`, undefined, true);
	await pageSite(layout, '', '', true);
	await siteCall('DELETE', `/api/layouts/${id}`, undefined, true);
	return async () => {
		if (!doc) return;
		await siteCall('POST', '/api/layouts', layoutDocument(doc), true);
		// In the site first, where its language is set, then at its address under the prefix.
		await pageSite(layout, s.key, '', true);
		await setTranslationCall(s, made.target, made.language, made.of, true);
		await pageSite(layout, s.key, address, true);
		if (parent) await siteCall('POST', at(s.id, '/pages/parent'), { layout, parent, address }, true);
		if (order) await siteCall('POST', at(s.id, '/pages/order'), { order: { [layout]: order } }, true);
	};
}

/** New Translation's post deleted, its entry with it; what makes it again: its record with the
    same id, its language and original set. */
async function deletePostCopy(s: SiteInfo, made: Translated): Promise<() => Promise<void>> {
	const r = await siteCall<DbRecord>('DELETE', recordUrl(made.post!), undefined, true);
	return async () => {
		if (!r) return;
		await siteCall('POST', '/api/database/records', { id: r.id, data: tagged(r) }, true);
		await setTranslationCall(s, made.target, made.language, made.of, true);
	};
}

/** A Page's or a post's language and original set (docs/library/sites/languages.md#translations);
    undoing sets them back, a draft Page at the address and under the parent it had. */
export async function setTranslation(s: SiteInfo, target: string, language: string, of: string, name = t('Set Translation')): Promise<boolean> {
	const before = s.translations?.[target];
	const was = { language: before?.language || s.language || '', of: before?.of ?? '' };
	const layout = target.startsWith('page:') ? target.slice('page:'.length) : '';
	const draft = layout ? s.drafts.find((d) => d.layout === layout)?.address : undefined;
	const parent = s.parents?.[layout] ?? '';
	const put = async (l: string, o: string, quiet: boolean) => {
		const done = await setTranslationCall(s, target, l, o, quiet);
		await refresh(s.id);
		return done;
	};
	if (!(await put(language, of, false))) return false;
	history.push({
		name,
		undo: async () => {
			await put(was.language, was.of, true);
			if (draft) await siteCall('POST', at(s.id, '/pages/parent'), { layout, parent, address: draft }, true);
			await refresh(s.id);
		},
		redo: async () => void (await put(language, of, true))
	});
	return true;
}
