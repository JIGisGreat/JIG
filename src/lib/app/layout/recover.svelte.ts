/* Reading the saved layout for the window (docs/editors/window/workspaces.md#a-layout-that-cant-be-read):
   what's sound is used as it is, what's malformed is mended or dropped, and a layout that can't
   be used at all gives way to the startup set. Whenever anything is changed, the layout as it was
   is kept first (`layout.json.bad`) and the user told, so one is never silently replaced and
   saved over. */

import { toast } from '#lib/state/toast.svelte.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';
import { EDITORS } from '../editors.ts';
import type { AreaTree, SavedLayout } from '../layout.svelte.ts';
import { normalizeLayout } from './normalize.ts';
import { templates } from './templates.svelte.ts';
import { area, relabel, split, uid } from './tree.svelte.ts';

const KNOWN: ReadonlySet<string> = new Set(Object.keys(EDITORS));

/** The layout for a new window when the engine ships none and is away: the first tiled template,
    or a node editor over an Info editor when every one is a canvas. */
function fallback(): SavedLayout {
	const first = templates.list.find((w) => w.root);
	const root = first?.root ? relabel(structuredClone($state.snapshot(first.root) as AreaTree)) : split('column', 0.78, area('node'), area('info'));
	const ws = { id: uid('w'), name: first?.name ?? 'Layout', root };
	return { version: 1, workspaces: [ws], active: ws.id };
}

/** What a new install starts with, from the engine: Home and the shipped startup workspaces. */
async function startup(): Promise<SavedLayout> {
	try {
		const res = await fetch('/api/layout/startup');
		if (res.ok) {
			const got = normalizeLayout(await res.json(), KNOWN, uid);
			if (got) return got.layout as unknown as SavedLayout;
		}
	} catch {
		/* the engine is away: the first template does */
	}
	return fallback();
}

/** Keep a copy of the layout file beside it. Throws if that can't be done, so nothing is shown
    or saved over a layout that isn't kept. */
async function keep(): Promise<string | null> {
	const res = await fetch('/api/layout/set-aside', { method: 'POST' });
	if (!res.ok) throw new Error(`the layout couldn't be kept: engine responded ${res.status}`);
	return ((await res.json()) as { kept: string | null }).kept;
}

function said(kept: string | null, mended: boolean): void {
	const where = kept ? t('A copy is kept as {name}, in the config folder.', { name: kept }) : '';
	const what = mended ? t('Part of your saved layout couldn’t be read, and was left out or mended.') : t('Your saved layout couldn’t be read, so the window starts from the shipped one.');
	toast.warning(`${what} ${where}`.trim(), 20000, undefined, true);
}

/** The saved layout as the engine gave it, as the layout to load, and whether it's new (none was
    there, or it was replaced). */
export async function recoverLayout(saved: unknown): Promise<{ data: SavedLayout; fresh: boolean }> {
	const rec = saved && typeof saved === 'object' && !Array.isArray(saved) ? (saved as Record<string, unknown>) : null;
	// None yet.
	if (!rec || !Object.keys(rec).length) return { data: await startup(), fresh: true };
	// The engine found its file unreadable and has kept a copy already.
	if (typeof rec.set_aside === 'string' && !('workspaces' in rec)) {
		said(rec.set_aside, false);
		return { data: await startup(), fresh: true };
	}
	const got = normalizeLayout(saved, KNOWN, uid);
	if (got && !got.repaired) return { data: got.layout as unknown as SavedLayout, fresh: false };
	said(await keep(), !!got);
	return got ? { data: got.layout as unknown as SavedLayout, fresh: false } : { data: await startup(), fresh: true };
}
