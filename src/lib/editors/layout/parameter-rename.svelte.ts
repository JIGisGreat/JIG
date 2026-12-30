/* A Web Template's parameter renamed (docs/editors/sites/list-and-sidebar.md#renaming-a-parameter): posts
   drawn in it keep its value under a record field of its name, so renaming it offers to rename
   that field in them too. The engine's Rename Post Field renames the parameter in the saved
   template and the field in every post, and it's one undo step, which renames both back, as
   Rename Item Field is (field-rename.svelte.ts). A draft with unsaved changes takes the rename in
   the same step, so saving it keeps it. Declined, or with no post to rename, only the parameter
   is renamed, as any change to the layout is. */

import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { askEither, askFirst } from '#lib/app/asking.svelte.ts';
import { findDraft } from '#lib/app/drafts.svelte.ts';
import { engineCall } from '#lib/app/engine.svelte.ts';
import { history, type Step } from '#lib/app/undo.svelte.ts';
import { toast } from '#lib/state/toast.svelte.ts';
import { rewriting, type LayoutDoc } from './draft.svelte.ts';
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
    `posts`, only those posts, each with the field to write (undoing and redoing it exactly), and
    `from`, the name they're found by, whatever the template calls the parameter by then. */
async function renamed(w: LayoutInfo, parameter: string, to: string, posts?: Record<string, string>, from?: string): Promise<Renamed | null> {
	return rewriting(w.key, async () => {
		const done = await engineCall<Renamed>('POST', `/api/layouts/${w.id}/post-fields/rename`, { parameter, to, posts, from });
		if (done) await loadLayoutDoc(w.id);
		return done;
	});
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
			undo: async () => void (await renamed(w, parameter, done.from, was, done.to)),
			redo: async () => void (await renamed(w, parameter, done.to, now, done.from))
		},
		into
	);
	const n = done.renamed.length;
	const skipped = done.skipped.length;
	toast.success(
		skipped
			? `${rpt(['Renamed the field in {n} post.', 'Renamed the field in {n} posts.'], { n })} ${rpt(['{n} kept its own: it has a field of the new name.', '{n} kept their own: they have a field of the new name.'], { n: skipped })}`
			: rpt(['Renamed the field in {n} post', 'Renamed the field in {n} posts'], { n })
	);
	return true;
}

const plain = (x: string) => x.replace(/[\s_-]+/g, '').toLowerCase();

/** The name of another of `params` than `p` that `to` would match, if any. */
const taken = (params: LayoutParameter[], p: LayoutParameter, to: string): string | undefined => params.find((x) => x.id !== p.id && plain(x.name) === plain(to))?.name;

/** Rename `w`'s parameter `p` to `to`, offering to rename its field in the posts drawn in it when
    `w` is a Web Template whose saved copy has `p` and some post keeps its value by name. False
    when the name is another parameter's, the question is cancelled or the engine's rename
    fails, and nothing is renamed. */
export async function renameParameter(w: LayoutInfo, p: LayoutParameter, to: string): Promise<boolean> {
	const name = t('Rename Parameter');
	const web = w.type === 'web_template';
	const parameters = findLayout(w.key)?.parameters ?? [];
	const saved = web ? parameters.find((x) => x.id === p.id) : undefined;
	if (web && plain(to) !== plain(p.name)) {
		const here = taken(w.parameters, p, to);
		if (here !== undefined) {
			toast.error(rpt('“{template}” has a parameter named “{name}” already', { template: w.name, name: here }));
			return false;
		}
		const there = saved && plain(to) !== plain(saved.name) ? taken(parameters, p, to) : undefined;
		if (there !== undefined) {
			toast.error(rpt('Save “{template}” first: its saved copy still has a parameter named “{name}”', { template: w.name, name: there }));
			return false;
		}
	}
	let asked: Asked | null = null;
	if (saved && saved.name !== to) {
		asked = await engineCall<Asked>('GET', `/api/layouts/${w.id}/post-fields/rename?${new URLSearchParams({ parameter: p.id, to })}`);
		if (!asked) return false;
	}
	const alone = async () => {
		await updateParameter(w, p.id, { name: to }, name);
		return true;
	};
	const about = { template: w.name, from: saved?.name ?? p.name };
	if (!asked?.renamed) {
		if (!asked?.skipped) return alone();
		// Every post keeping the value would be left with it under the old name.
		const go = await askFirst({
			title: t('Rename the parameter anyway?'),
			description: t(
				[
					'{n} post drawn in “{template}” keeps its value under the field “{from}”, and can’t take the name “{to}”: it’s a field JIG reads, or the post has one of that name already. Renaming the parameter leaves that value undrawn.',
					'{n} posts drawn in “{template}” keep their values under the field “{from}”, and can’t take the name “{to}”: it’s a field JIG reads, or the posts have one of that name already. Renaming the parameter leaves those values undrawn.'
				],
				{ n: asked.skipped, ...about, to }
			),
			label: name
		});
		return go ? alone() : false;
	}
	let description = t(
		[
			'{n} post drawn in “{template}” keeps its value under the field “{from}”. Rename the field there too, so the post keeps showing it?',
			'{n} posts drawn in “{template}” keep their values under the field “{from}”. Rename the field there too, so the posts keep showing them?'
		],
		{ n: asked.renamed, ...about }
	);
	if (asked.skipped)
		description += ` ${t(['{n} other has a field of the new name already and keeps its own.', '{n} others have a field of the new name already and keep their own.'], { n: asked.skipped })}`;
	const choice = await askEither({
		title: t('Rename the field in posts too?'),
		description,
		label: t('Rename in Posts'),
		other: t('Parameter Only')
	});
	if (choice === null) return false;
	if (choice === 'other') return alone();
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
