/* Import and export (docs/library/sharing/README.md): the File menu, dropping a file on the window,
   and the dialogs they open. The engine does the work (`/api/import/inspect`, `/api/import`,
   `/api/export`, `/api/backup`), reading and writing the files the user picks in the file dialog
   (file-dialog.svelte.ts); this module asks the user what the engine needs to know. Every import
   shows what the file holds first (its types are `package-info.ts`'); a backup's and a shared
   package's export shows its fingerprint. Exporting is `exports.svelte.ts`', and the defaults'
   states and restoring one `defaults.ts`'. */

import { api, findOpen, type Workflow } from '#lib/graph/workflow.svelte.ts';
import { baseName } from '#lib/editors/files/files.svelte.ts';
import { chooseFile } from '#lib/editors/files/file-dialog.svelte.ts';
import { nodeSpace } from '#lib/graph/NodeEditor.svelte';
import { showWorkflow } from '#lib/graph/show-workflow.ts';
import { clientHeaders, onDataChange, report } from './engine.svelte.ts';
import { failure, message } from './errors.ts';
import { kindOf } from './kinds.ts';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { listOf } from '#lib/utils/list.ts';
import { activeWorkspace, addWorkspace, findArea, holdLayout, layout, shownAreas, type Workspace } from './layout.svelte.ts';

export type Conflict = 'replace' | 'keep_both' | 'skip';

/** A file dropped on the window, sent as it is (`/api/import/upload`), or the path of one the
    engine reads. */
export type ImportSource = { upload: string } | { path: string };

export type { PackageItem, PackageInfo, Clash, UpdateOffer, Signature, Acting, Shown, HereActing, Compared, Keep } from './package-info.ts';
import type { Compared, HereActing, Keep, PackageInfo } from './package-info.ts';

interface ImportResult {
	conflicts: PackageInfo['conflicts'];
	workflows: { id: string; name: string }[];
	workspaces: { id: string; name: string; root?: Workspace['root']; canvas?: Workspace['canvas'] }[];
	skipped: { id: string; name: string; why: string }[];
	/** Automations that arrived off, things whose *Never Ask* was reset, and dashboards and
	    widgets made to run when asked, with how many
	    (docs/library/sharing/importing.md#trust-at-import). */
	turned_off: { id: string; name: string }[];
	reset: { kind: string; id: string; count: number }[];
	manual: { kind: string; id: string; count: number }[];
	here: HereActing[];
	imported: Record<string, { id: string; name: string }[]>;
	layout: boolean;
}

/** An export written: where, and its fingerprint. */
export interface Exported {
	what: string;
	path: string;
	fingerprint: string;
	/** The secrets typed on its nodes, left out (docs/library/sharing/exporting.md#secrets). */
	left_out?: string[];
	/** What each automation in it left behind, as this install's. */
	left_behind?: { name: string; what: string[] }[];
	/** Python Scripts' files it couldn't carry (docs/library/sharing/packages.md#scripts-carried). */
	not_carried?: string[];
}

/** The dialogs (`SharingDialogs.svelte`, mounted once in the window). */
export const sharing = $state<{
	/** A file being imported: what it holds, waiting for the user to import it. */
	importing: { source: ImportSource; file: string; info: PackageInfo } | null;
	/** A workflow being exported: the file dialog is open, with its options. */
	exporting: { id: string; name: string; dirty: boolean } | null;
	/** A backup being exported: the file dialog is open, with what to leave out. */
	backup: boolean;
	/** A workspace being exported: the file dialog is open, with its options. */
	workspace: boolean;
	/** The Share Assets dialog, with the assets chosen. */
	share: { keys: string[] } | null;
	/** A backup or a shared package just written, for its fingerprint. */
	exported: Exported | null;
}>({ importing: null, exporting: null, backup: false, workspace: false, share: null, exported: null });

// ── Where things are shown ───────────────────────────────────────────────────

/** The node editor area used last in the active workspace, else its first. */
export function nodeArea() {
	const ws = activeWorkspace();
	const nodes = ws ? shownAreas(ws).filter((a) => a.type === 'node') : [];
	return nodes.find((a) => a.id === layout.lastNode) ?? nodes[0];
}

/** The workflow the File menu acts on: the one in the node editor used last. */
export function currentWorkflow(): Workflow | undefined {
	const area = nodeArea();
	return area ? findOpen(nodeSpace(findArea(area.id) ?? area).workflow) : undefined;
}

// ── Importing ────────────────────────────────────────────────────────────────

/** Read what a file holds and show it in the Import dialog, where the user imports it.
    Returns whether it's shown. */
export async function inspectImport(source: ImportSource, file: string): Promise<boolean> {
	try {
		const info = await api<PackageInfo>('/api/import/inspect', { method: 'POST', body: JSON.stringify({ ...source, name: file }) });
		sharing.importing = { source, file, info };
		return true;
	} catch (e) {
		report('error', rpt('Couldn\'t import “{file}”: {error}', { file, error: message(e) }));
		return false;
	}
}

/** Read what the file in the Import dialog holds again, once its signer is trusted, keeping what
    the user chose in the dialog. */
export async function refreshImport(): Promise<void> {
	const i = sharing.importing;
	if (!i) return;
	try {
		const info = await api<PackageInfo>('/api/import/inspect', { method: 'POST', body: JSON.stringify({ ...i.source, name: i.file }) });
		if (sharing.importing === i) i.info = info;
	} catch (e) {
		report('error', rpt('Couldn\'t import “{file}”: {error}', { file: i.file, error: message(e) }));
	}
}

/** Compare a fingerprint the sender gave, as pasted, with the file's. The engine answers, so the
    dialog and Inspect Package take the same things (docs/library/sharing/signing.md#fingerprints).
    */
export async function compareFingerprint(fingerprint: string, expected: string): Promise<Compared> {
	try {
		return (await api<{ compared: Compared }>('/api/import/compare', { method: 'POST', body: JSON.stringify({ fingerprint, expected }) })).compared;
	} catch {
		return '';
	}
}

/** Import a file the Import dialog showed, `file` its name for the Imports list. `layout` puts
    a backup's window back, and then this window loads again; without `backgrounds`, the
    background pictures it carries are left out
    (docs/library/sharing/packages.md#background-pictures); `keep` is the Keep ticks
    (docs/library/sharing/importing.md#trust-at-import); `fingerprint`, Inspect's, so a file that
    changed since it was shown is refused (docs/library/sharing/signing.md#fingerprints). The user
    has seen it in the Import dialog, so one unsigned or by a signer JIG doesn't trust is allowed; a
    broken signature is still refused (docs/library/sharing/signing.md#checked-at-import). */
export async function importFrom(
	source: ImportSource,
	file: string,
	conflict: Conflict,
	opts: { layout?: boolean; backgrounds?: boolean; keep?: Keep; fingerprint?: string; update?: boolean } = {}
): Promise<void> {
	const { layout = false, backgrounds = true, keep = { automations: false, approvals: false }, fingerprint = '', update = false } = opts;
	const body = { ...source, name: file, conflict, layout, backgrounds, keep_automations: keep.automations, keep_approvals: keep.approvals, fingerprint, allow_untrusted: true, update };
	let result: ImportResult;
	try {
		result = await api<ImportResult>('/api/import', { method: 'POST', body: JSON.stringify(body) });
	} catch (e) {
		forgetImport(source);
		return report('error', rpt('Couldn\'t import “{file}”: {error}', { file, error: message(e) }));
	}
	if (result.layout) return; // every window loads again (the `reset` announcement)
	for (const s of result.skipped) report('info', rpt('Skipped “{name}”: {why}.', { name: s.name, why: s.why }));
	for (const a of result.turned_off)
		report('info', rpt('The automation “{name}” arrived off: turn it on in the Automations editor once you\'ve looked at it.', { name: a.name }));
	const reset = result.reset.reduce((n, r) => n + r.count, 0);
	if (reset)
		report('info', rpt([
			'A tool set to Never Ask was reset to Default: your Preferences › AI decides. Set it back in its agent\'s, skill\'s or node\'s Tools once you\'ve looked at it.',
			'{n} tools set to Never Ask were reset to Default: your Preferences › AI decides. Set one back in its agent\'s, skill\'s or node\'s Tools once you\'ve looked at it.'
		], { n: reset }));
	const editors = (r: { kind: string }) => r.kind === 'workspace' || r.kind === 'window';
	const live = result.manual.filter(editors).reduce((n, r) => n + r.count, 0);
	if (live)
		report('info', rpt([
			'A node editor in what was imported had Live on, which runs its workflow as soon as it\'s shown: it arrived off. Turn it on in its header once you\'ve looked at the workflow.',
			'{n} node editors in what was imported had Live on, which runs their workflows as soon as they\'re shown: they arrived off. Turn one on in its header once you\'ve looked at the workflow.'
		], { n: live }));
	const manual = result.manual.filter((r) => !editors(r)).reduce((n, r) => n + r.count, 0);
	if (manual)
		report('info', rpt([
			'A workflow that ran when a dashboard or widget was shown now runs only when asked: set it back in its Runs once you\'ve looked at it.',
			'{n} workflows that ran when a dashboard or widget was shown now run only when asked: set one back in its Runs once you\'ve looked at it.'
		], { n: manual }));
	for (const h of result.here) report('info', hereWords(h, keep));
	// Imported workspaces join the window, as Blender's appended workspaces do.
	for (const ws of result.workspaces) addWorkspace(ws);
	const kinds = Object.keys(result.imported);
	if (kinds.length === 1 && kinds[0] === 'workflows') await showWorkflow(result.workflows[0].id);
	else if (kinds.length) report('info', rpt('Imported {what} from “{file}”.', { what: importedWords(result.imported), file }), {}, 4000);
}

/** What was done to something here that runs what was imported, in a sentence. */
function hereWords(h: HereActing, keep: Keep): string {
	const done: string[] = [];
	if (h.off) done.push(keep.automations ? rpt('is still on') : rpt('was turned off'));
	if (h.never?.length) done.push(keep.approvals || h.locked ? rpt('still calls it unasked') : rpt('now asks before calling it'));
	if (h.manual?.length) done.push(keep.automations ? rpt('still runs it when shown') : rpt('now runs it only when asked'));
	if (h.behaviour) done.push(rpt('runs it with every message'));
	const uses = listOf(h.uses.map((name) => rpt('“{name}”', { name })));
	return rpt('The {kind} “{name}” runs {uses}, which was imported: it {done}.', { kind: kindOf(h.kind).name, name: h.name, uses, done: listOf(done) });
}

/** “2 workflows, an agent and the database”. */
function importedWords(imported: ImportResult['imported']): string {
	const parts = Object.entries(imported).map(([k, list]) => {
		if (k === 'database') return rpt('the database');
		if (k === 'chats') return list[0]?.name ?? rpt('chats');
		return kindOf(k).count(list.length);
	});
	return listOf(parts);
}

/** Pick a file in the file dialog and import it. */
export function chooseImport(): void {
	chooseFile({
		title: t('Import'),
		action: t('Import'),
		action_icon: 'lucide:file-down',
		mode: 'open',
		extensions: ['.jig', '.zip', '.json', '.md'],
		onpick: async (path) => { await inspectImport({ path }, baseName(path)); }
	});
}

/** Files dropped on the window. Returns whether it took the drop. */
export async function importDropped(e: DragEvent): Promise<boolean> {
	const files = [...(e.dataTransfer?.files ?? [])].filter((f) => /\.(jig|zip|json|md)$/i.test(f.name));
	if (!files.length) return false;
	// One at a time: the dialog shows one file. Sent as it is, bytes and all; the engine keeps it
	// until it's imported or the dialog closes (`forgetImport`).
	const file = files[0];
	let upload: string;
	try {
		const res = await fetch(`/api/import/upload?name=${encodeURIComponent(file.name)}`, { method: 'POST', body: file, headers: clientHeaders });
		if (!res.ok) throw await failure(res);
		upload = ((await res.json()) as { upload: string }).upload;
	} catch (err) {
		report('error', rpt('Couldn\'t import “{file}”: {error}', { file: file.name, error: message(err) }));
		return true;
	}
	if (!(await inspectImport({ upload }, file.name))) forgetImport({ upload }); // unreadable
	return true;
}

/** Let go of a dropped file nothing will import: the Import dialog was cancelled, or the import
    failed. A successful import lets go of it in the engine. */
export function forgetImport(source: ImportSource): void {
	if ('upload' in source) void fetch(`/api/import/upload/${source.upload}`, { method: 'DELETE', headers: clientHeaders }).catch(() => undefined);
}

// ── Delete Everything (docs/library/sharing/defaults.md#delete-everything) ─────────────

/** Start over with only the defaults: everything made is deleted, and the window loads again.
    Called with the authenticator's `code` where the engine asks for one, otherwise once the user
    has typed the words in the language shown; the engine is sent its own. */
export async function deleteEverything(opts: { variables: boolean; files: boolean; code?: string }): Promise<boolean> {
	try {
		const confirm = opts.code ? { code: opts.code } : { confirm: 'delete everything' };
		await api('/api/delete-everything', { method: 'POST', body: JSON.stringify({ ...confirm, variables: opts.variables, files: opts.files }) });
		startAgain();
		return true;
	} catch (e) {
		report('error', rpt('Couldn\'t delete everything: {error}', { error: message(e) }));

		return false;
	}
}

let restarting = false;

function startAgain(): void {
	if (restarting) return;
	restarting = true;
	holdLayout();
	location.reload();
}

// Done from another window: this one starts again too.
onDataChange((c) => {
	if (c.what === 'reset') startAgain();
});
