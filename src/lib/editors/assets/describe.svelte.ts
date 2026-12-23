/* Draft Description (docs/library/assets.md#drafting-a-description): the engine runs Describe
   Asset, a default workflow, over an asset, and the draft goes into the description field as an
   edit of it, saved as the field's own edits are. The button is `DescribedField.svelte`'s. */

import { engineCallOrThrow } from '#lib/app/engine.svelte.ts';
import { listDefaults, restoreDefault } from '#lib/app/defaults.ts';
import { message } from '#lib/app/errors.ts';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { toast } from '#lib/state/toast.svelte.ts';

/** The default workflow that writes them. */
export const DESCRIBER = 'default-describe-asset';

/** The assets being described, by key, so each button shows its own wait. */
export const drafting = $state<Record<string, boolean>>({});

/** Describe Asset's draft for the asset `key`, or null when it couldn't run (said in a toast).
    `draft` is what's unsaved: a workflow's whole document, or another kind's changed fields. */
export async function draftDescription(key: string, name: string, draft?: unknown): Promise<string | null> {
	drafting[key] = true;
	try {
		const out = await engineCallOrThrow<{ description: string }>('POST', '/api/assets/describe', { key, ...(draft ? { draft } : {}) });
		if (!out.description) toast.warning(rpt('Describe Asset gave no description for “{name}”', { name }));
		return out.description || null;
	} catch (e) {
		await failed(name, message(e));
		return null;
	} finally {
		delete drafting[key];
	}
}

/** Say why, and offer Describe Asset back when it's the workflow that's missing. */
async function failed(name: string, error: string): Promise<void> {
	const said = rpt('Couldn’t draft a description for “{name}”: {error}', { name, error });
	const state = (await listDefaults().catch(() => [])).find((d) => d.id === DESCRIBER);
	if (state && (state.status === 'deleted' || state.status === 'new')) {
		toast.error(said, 10000, { label: t('Add Describe Asset'), onclick: () => void restoreDefault(DESCRIBER, t('Describe Asset')) });
	} else toast.error(said, 8000);
}
