/* Exporting (docs/library/sharing/README.md): a workflow, a workspace, a backup, a shared package
   and a prompt, each to a file picked in the file dialog (file-dialog.svelte.ts), with the options
   in its sidebar (SharingDialogs.svelte, ShareDialog.svelte). The engine writes the file
   (`/api/export`, `/api/backup`). A backup's and a shared package's export shows its
   fingerprint. */

import type { Snippet } from 'svelte';
import { api, findOpen, type Workflow } from '#lib/graph/workflow.svelte.ts';
import { chooseFile } from '#lib/editors/files/file-dialog.svelte.ts';
import { nodeSpace } from '#lib/graph/NodeEditor.svelte';
import { report } from './engine.svelte.ts';
import { message } from './errors.ts';
import { activeWorkspace, workspaceAreas, workspaceName } from './layout.svelte.ts';
import { sharing } from './sharing.svelte.ts';
import { newName, rpt, t } from '#lib/i18n/i18n.svelte.ts';

/** The export dialogs' ticks: background pictures, and the workflows in the catalogues tool
    entries name (docs/library/sharing/exporting.md#what-exports-leave-out); the SSH key it's signed
    with (docs/library/sharing/signing.md#sign-with), and its author's version and id
    (docs/library/sharing/versions.md), which the engine checks. */
export interface ExportOptions {
	backgrounds: boolean;
	tool_catalogues: boolean;
	sign_package_with?: string;
	version?: string;
	package_id?: string;
}

/** The file name an export starts with, ending in `.jig` (the engine names what it writes so,
    whatever the name ends in). */
export function exportName(name: string, extension = '.jig'): string {
	return `${name.replace(/[\\/:*?"<>|]+/g, ' ').trim() || newName('export')}${extension}`;
}

/** The secrets an export left out, in a line: the first few, and how many more. */
export function leftOut(left: string[]): string {
	return left.length > 3 ? rpt(['{names} and {n} more', '{names} and {n} more'], { names: left.slice(0, 3).join('; '), n: left.length - 3 }) : left.join('; ');
}

/** Copy a package's fingerprint, to publish or compare it. */
export function copyFingerprint(text: string): void {
	void navigator.clipboard?.writeText(text).then(
		() => report('info', rpt('Copied the fingerprint.'), {}, 2000),
		() => report('error', rpt("Couldn't copy: the browser didn't allow it."))
	);
}

/** Export to a file the engine writes. A backup or a shared package shows its fingerprint;
    an export of a workflow or a workspace says where it went. Either says which secrets typed on
    nodes were left out (docs/library/sharing/exporting.md#secrets), and which Python Scripts' files
    it couldn't carry (docs/library/sharing/packages.md#scripts-carried). */
async function exportTo(path: string, what: string, body: Record<string, unknown>, endpoint = '/api/export'): Promise<boolean> {
	try {
		const done = await api<{ path: string; fingerprint: string; left_out?: string[]; not_carried?: string[] }>(endpoint, { method: 'POST', body: JSON.stringify({ ...body, path }) });
		const left = done.left_out ?? [];
		const uncarried = done.not_carried ?? [];
		if (endpoint === '/api/backup' || body.kind === 'share') sharing.exported = { what, ...done };
		else if (left.length)
			report('warning', rpt('Exported “{what}” to {path} without the secrets typed on its nodes, for whoever imports it to type their own: {secrets}.', { what, path: done.path, secrets: leftOut(left) }), {}, 8000);
		else if (!uncarried.length) report('info', rpt('Exported “{what}” to {path}.', { what, path: done.path }), {}, 3000);
		if (uncarried.length && endpoint !== '/api/backup' && body.kind !== 'share')
			report('warning', rpt('Exported “{what}” to {path} without the Python Scripts\' files it couldn\'t carry: {scripts}.', { what, path: done.path, scripts: leftOut(uncarried) }), {}, 8000);
		return true;
	} catch (e) {
		report('error', rpt('Couldn\'t export “{what}”: {error}', { what, error: message(e) }));
		return false;
	}
}

/** Export a backup of everything to a file picked in the file dialog, which shows what can be
    left out in its sidebar (SharingDialogs.svelte). */
export function askBackup(): void {
	sharing.backup = true;
}

export function exportBackup(path: string, opts: { chats: boolean; database: boolean; layout: boolean; backgrounds: boolean; sign_package_with: string }): Promise<boolean> {
	return exportTo(path, 'Backup', opts, '/api/backup');
}

/** The Share Assets dialog, with these assets (by key) chosen. */
export function askShare(keys: string[] = []): void {
	sharing.share = { keys };
}

/** Export assets as a shared package. The engine refuses one without its details. */
export function exportShare(path: string, keys: string[], name: string, description: string, opts: ExportOptions): Promise<boolean> {
	return exportTo(path, name || newName('Package'), { kind: 'share', items: keys, name, description, ...opts });
}

/** Export a workflow: the file dialog opens with the export options in its sidebar
    (SharingDialogs.svelte). It must be saved: the saved version is exported. */
export function askExport(wf: Workflow | undefined): void {
	if (!wf) return report('info', rpt('Show a workflow in a Node Editor to export it.'), {}, 3000);
	if (!wf.persisted) return report('info', rpt('Save “{name}” first: the saved version is exported.', { name: wf.name }), {}, 3000);
	sharing.exporting = { id: wf.id, name: wf.name, dirty: wf.dirty };
}

/** Export a saved workflow to a file: with what it links (a package), or with links made local. */
export async function exportWorkflow(path: string, id: string, name: string, local: boolean, opts: ExportOptions): Promise<void> {
	await exportTo(path, name, { workflows: [id], local, ...opts, tool_catalogues: opts.tool_catalogues && !local });
}

/** Export a prompt as its own Markdown file, named after it, with its id in its front matter so
    importing it finds the prompt again (docs/library/sharing/exporting.md#a-single-prompt). The
    saved version is exported. */
export function exportPrompt(prompt: { key: string; name: string }): void {
	chooseFile({
		title: t('Export “{name}”', { name: prompt.name }),
		action: t('Export'),
		action_icon: 'lucide:file-up',
		mode: 'save',
		name: exportName(prompt.name, '.md'),
		extensions: ['.md'],
		extension: '.md',
		onpick: async (path) => {
			await exportTo(path, prompt.name, {}, `/api/prompts/${encodeURIComponent(prompt.key)}/export`);
		}
	});
}

/** Export the active workspace: the file dialog opens with the export options in its sidebar
    (SharingDialogs.svelte). */
export function askWorkspace(): void {
	if (activeWorkspace()) sharing.workspace = true;
}

/** Export the active workspace, with the workflows its node editors show, to a file picked in
    the file dialog, with `options` in its sidebar and `opts` read once a file is picked. */
export function exportWorkspace(options: Snippet, opts: () => ExportOptions): void {
	const ws = activeWorkspace();
	if (!ws) return void (sharing.workspace = false);
	const shown = workspaceAreas(ws)
		.filter((a) => a.type === 'node')
		.map((a) => nodeSpace(a).workflow)
		.filter((id): id is string => !!id && !!findOpen(id)?.persisted);
	const name = workspaceName(ws);
	const shape = ws.canvas ? { canvas: $state.snapshot(ws.canvas) } : { root: $state.snapshot(ws.root) };
	chooseFile({
		title: t('Export “{name}”', { name }),
		action: t('Export'),

		action_icon: 'lucide:file-up',
		mode: 'save',
		name: exportName(name),
		extensions: ['.jig'],
		extension: '.jig',
		options,
		onpick: async (path) => {
			sharing.workspace = false;
			await exportTo(path, name, { workflows: [...new Set(shown)], workspaces: [{ id: ws.id, name, icon: ws.icon ?? null, icon_colour: ws.icon_colour ?? null, ...shape }], name, ...opts() });
		},
		oncancel: () => (sharing.workspace = false)
	});
}
