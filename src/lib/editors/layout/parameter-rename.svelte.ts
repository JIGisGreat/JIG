/* A Web Template's parameter renamed (docs/editors/sites/list-and-sidebar.md#renaming-a-parameter): posts
   drawn in it keep its value under a record field of its name, so renaming it offers to rename
   that field in them too. The engine's Rename Post Field renames the parameter in the saved
   template and the field in every post, and it's one undo step, which renames both back, as
   Rename Item Field is (field-rename.svelte.ts). A draft with unsaved changes takes the rename in
   the same step, so saving it keeps it. Declined, or with no post to rename, only the parameter
   is renamed, as any change to the layout is. */

import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { askEither } from '#lib/app/asking.svelte.ts';
import { findDraft } from '#lib/app/drafts.svelte.ts';
import { engineCall } from '#lib/app/engine.svelte.ts';
import { history, type Step } from '#lib/app/undo.svelte.ts';
import { toast } from '#lib/state/toast.svelte.ts';
import type { LayoutDoc } from './draft.svelte.ts';
import { findLayout, loadLayoutDoc, updateParameter, type LayoutInfo, type LayoutParameter } from './layouts.svelte.ts';

interface Asked {
	renamed: number;
	skipped: number;
}

interface Renamed {
	from: string;
	to: string;
	renamed: string[];
	skipped: string[];
	/** Each renamed post's field before and after, by its id. */
	fields: Record<string, { from: string; to: string }>;
}

/** The engine's rename, its layout shown again at once rather than when the announcement comes;
    `posts`, only those posts, each with the field to write (undoing and redoing it exactly). */
async function renamed(w: LayoutInfo, parameter: string, to: string, posts?: Record<string, string>): Promise<Renamed | null> {
	const done = await engineCall<Renamed>('POST', `/api/layouts/${w.id}/post-fields/rename`, { parameter, to, posts });
	if (done) await loadLayoutDoc(w.id);
	return done;
}

/** The engine's rename as an undo step, into `into`; undo gives the same posts back the fields
    they had, and redo the ones it gave them. False when the engine didn't rename. */
async function renameStep(w: LayoutInfo, parameter: string, to: string, name: string, into: Step[] | null): Promise<boolean> {
	const done = await renamed(w, parameter, to);
	if (!done) return false;
	const side = (k: 'from' | 'to') => Object.fromEntries(Object.entries(done.fields).map(([id, f]) => [id, f[k]]));
	const was = side('from');
	const now = side('to');
	history.push(
		{
			name,
			undo: async () => void (await renamed(w, parameter, done.from, was)),
			redo: async () => void (await renamed(w, parameter, done.to, now))
		},
		into
	);
	const n = done.renamed.length;
	const said = rpt(['Renamed the field in {n} post', 'Renamed the field in {n} posts'], { n });
	const skipped = done.skipped.length;
	toast.success(skipped ? `${said} ${rpt(['{n} kept its own: it has a field of the new name.', '{n} kept their own: they have a field of the new name.'], { n: skipped })}` : said);
	return true;
}

/** Rename `w`'s parameter `p` to `to`, offering to rename its field in the posts drawn in it when
    `w` is a Web Template whose saved copy has `p` and some post keeps its value by name. False
    when the question is cancelled or the engine's rename fails, and nothing is renamed. */
export async function renameParameter(w: LayoutInfo, p: LayoutParameter, to: string): Promise<boolean> {
	const name = t('Rename Parameter');
	const saved = w.type === 'web_template' ? findLayout(w.key)?.parameters.find((x) => x.id === p.id) : undefined;
	const asked =
		saved && saved.name !== to
			? await engineCall<Asked>('GET', `/api/layouts/${w.id}/post-fields/rename?${new URLSearchParams({ parameter: p.id, to })}`)
			: null;
	if (!asked?.renamed) {
		await updateParameter(w, p.id, { name: to }, name);
		return true;
	}
	const choice = await askEither({
		title: t('Rename the field in posts too?'),
		description: t(
			[
				'{n} post drawn in “{template}” keeps its value under the field “{from}”. Rename the field there too, so the post keeps showing it?',
				'{n} posts drawn in “{template}” keep their values under the field “{from}”. Rename the field there too, so the posts keep showing them?'
			],
			{ n: asked.renamed, template: w.name, from: saved?.name ?? p.name }
		),
		label: t('Rename in Posts'),
		other: t('Parameter Only')
	});
	if (choice === null) return false;
	if (choice === 'other') {
		await updateParameter(w, p.id, { name: to }, name);
		return true;
	}
	if (!findDraft<LayoutDoc>(w.key)?.dirty) return renameStep(w, p.id, to, name, history.into);
	// Unsaved changes stay unsaved: the draft takes the rename too, in the same step, once the
	// engine has made it, and as the draft is by then.
	let done = false;
	await history.together(name, async () => {
		const into = history.into;
		done = await renameStep(w, p.id, to, name, into);
		const draft = findDraft<LayoutDoc>(w.key);
		if (!done || !draft) return;
		const parameters = $state.snapshot(draft.doc.parameters).map((x) => (x.id === p.id ? { ...x, name: to } : x));
		history.within(into, () => draft.change({ parameters }, name));
	});
	return done;
}
