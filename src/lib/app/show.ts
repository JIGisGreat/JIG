/* What a workflow shows in this window (docs/architecture/operations/window.md#show): the engine's
   `show` events for this tab, from a request it made or a run it started, each opened as the
   command palette opens it (`openers.ts`), a workspace as its tab, an editor type as Open Editors says
   (`open-editor.svelte.ts`). Loaded once, by the window. */

import { CLIENT_ID, onWindowEvent, report } from './engine.svelte.ts';
import { layout, type EditorType } from './layout.svelte.ts';
import { EDITORS } from './editors.ts';
import { KINDS, type Found } from './openers.ts';
import { editorArea } from './open-editor.svelte.ts';
import { onWall } from './wall/wall-mode.svelte.ts';
import { rpt } from '#lib/i18n/i18n.svelte.ts';

/** Show what a key names, a workspace, a file or folder, or an editor type (`kind: 'editor'`, its
    type the `key`), as Show gives them. */
export async function show(target: Found): Promise<void> {
	if (target.kind === 'editor') {
		if (target.key in EDITORS) await editorArea(target.key as EditorType);
		return;
	}
	if (target.kind === 'workspace') {
		// As clicking its tab does; one gone since isn't there to show. A wall display has no
		// workspaces to show (docs/editors/dashboard/wall-display.md).
		if (!onWall() && layout.workspaces.some((ws) => ws.id === target.id)) layout.active = target.id;
		return;
	}
	const kind = KINDS[target.kind];
	if (!kind) return report('warning', rpt('This version can’t show a {kind}', { kind: target.kind }));
	await kind.open(target);
}

onWindowEvent((m) => {
	if (m.type === 'show' && m.window === CLIENT_ID) void show(m.target);
});
