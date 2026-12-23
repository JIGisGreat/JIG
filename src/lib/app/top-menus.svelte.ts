/* The top bar's menus (docs/editors/window/commands.md#top-bar-menus): JIG, File, Edit and Help, as
   the bar's buttons show them and as right-clicking the bar offers them. */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { showWorkflow } from '#lib/graph/show-workflow.ts';
import { workflows } from '#lib/graph/workflow.svelte.ts';
import { workflowIcon } from '#lib/graph/icons.ts';
import { preferences } from '#lib/state/preferences.svelte.ts';
import { account, signOut } from './account/account.svelte.ts';
import { addItems } from './add-menu.ts';
import { EDITORS } from './editors.ts';
import { activeWorkspace, layout, shownAreas } from './layout.svelte.ts';
import type { HeaderMenu } from './context-menu.svelte.ts';
import { report } from './engine.svelte.ts';
import { message } from './errors.ts';
import { askBackup, askExport, askShare, askWorkspace } from './exports.svelte.ts';
import { chooseImport, currentWorkflow } from './sharing.svelte.ts';
import { history } from './undo.svelte.ts';
import { undoItems } from './undo-items.ts';
import { dictation, toggleDictation } from './dictating.svelte.ts';
import { toggleVoiceNote, voiceNote } from './voice-note.svelte.ts';
import { openPalette } from './palette.svelte.ts';
import { openWhatsNew } from './whats-new/whats-new.svelte.ts';
import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';


/** What the menus open, drawn by the top bar. */
export const topBar = $state<{ about: boolean; confirm_revert: boolean }>({ about: false, confirm_revert: false });

/** Preferences, at a page or a section on one (`page/section`,
    docs/editors/preferences/layout.md#links), or on Interface. */
export function openPreferences(category: string | null = null): void {
	preferences.category = category;
	preferences.open = true;
}

/** Blender's app menu, under its logo: About (652f), then Sign Out while there's an account to
    sign out of (docs/architecture/sign-in/README.md). */
function jigItems(): MenuButtonItem[] {
	return [
		{ id: 'about', label: t('About JIG'), icon: 'lucide:info', onclick: () => (topBar.about = true) },
		...(account.authentication && !account.setup
			? [{ id: 'sign-out', label: t('Sign Out'), icon: 'lucide:log-out', separator: true, onclick: () => void signOut().catch((e) => report('error', rpt("Couldn't sign out: {error}", { error: message(e) }))) }]
			: [])
	];
}

/** Add (every kind JIG makes, `add-menu.ts`), open workflows, import and export
    (docs/library/sharing/README.md), and the defaults. It acts on the workflow in the node editor
    used last. */
function fileItems(): MenuButtonItem[] {
	const wf = currentWorkflow();
	const saved = workflows.saved.find((s) => s.id === wf?.id);
	const changed_default = saved?.default === 'changed' || (saved?.default && wf?.dirty);
	return [
		{ id: 'add', label: t('Add'), icon: 'lucide:plus', description: tip('Make anything JIG makes, and open it'), children: addItems() },
		{
			id: 'open',
			label: t('Open'),
			icon: 'lucide:folder-open',
			disabled: !workflows.saved.length,
			children: [...workflows.saved].sort((a, b) => a.name.localeCompare(b.name)).map((s) => ({
				id: `open:${s.id}`,
				label: s.name,
				icon: workflowIcon(s),
				hint: s.default === 'changed' ? t('changed default') : undefined,
				onclick: () => void showWorkflow(s.id)
			}))
		},
		{ id: 'import', label: t('Import…'), icon: 'lucide:file-down', separator: true, description: tip('A JIG file: a backup, a package, a workflow or a workspace, or a prompt’s Markdown file. It shows what the file holds first. You can also drop one on the window.'), onclick: chooseImport },
		{ id: 'export', label: t('Export Workflow…'), icon: 'lucide:file-up', disabled: !wf, onclick: () => askExport(wf) },
		{ id: 'export-ws', label: t('Export Workspace…'), icon: 'lucide:layout-dashboard', description: tip('The workspace and the workflows its node editors show'), onclick: () => askWorkspace() },
		{ id: 'share', label: t('Share Assets…'), icon: 'lucide:package', description: tip('A package for someone else: assets with their details, and what they use'), onclick: () => askShare() },
		{ id: 'backup', label: t('Export Backup…'), icon: 'lucide:archive', description: tip('Everything you’ve made, in one file'), onclick: askBackup },
		{
			id: 'revert',
			label: t('Revert to Default'),
			icon: 'lucide:rotate-ccw',
			separator: true,
			disabled: !changed_default || wf?.doc.locked,
			description: tip('Put this default workflow back as JIG ships it'),
			onclick: () => (topBar.confirm_revert = true)
		},
		{ id: 'defaults', label: t('Restore Defaults…'), icon: 'lucide:package-open', onclick: () => openPreferences('defaults') }
	];
}

/** Undo, Redo and the Undo History, which jumps to any step
    (docs/editors/window/saving-and-undo.md#undo), the Command Palette, as Blender's Menu Search
    (docs/editors/window/commands.md#command-palette), Dictate
    (docs/editors/window/status-bar.md#dictation), then Preferences, where Blender has it (f42c). */
function editItems(): MenuButtonItem[] {
	// Newest first, as in Blender; the current step is checked. "Original" is before them all.
	const steps: MenuButtonItem[] = [
		...history.steps
			.map((s, i) => ({
				id: `step:${i}`,
				label: s.name,
				hint: s.where?.(),
				checked: i === history.at - 1,
				onclick: () => void history.jump(i + 1)
			}))
			.reverse(),
		{ id: 'original', label: t('Original'), checked: history.at === 0, separator: history.steps.length > 0, onclick: () => void history.jump(0) }
	];
	return [
		...undoItems(),
		{ id: 'history', label: t('Undo History'), icon: 'lucide:history', separator: true, disabled: !history.steps.length, children: steps },
		{
			id: 'palette',
			label: t('Command Palette…'),
			icon: 'lucide:search',
			keys: t('F3', null, 'key'),
			description: tip('Find anything the menus can do, and what’s been made, by typing'),
			separator: true,
			onclick: () => openPalette()
		},
		{
			id: 'dictate',
			label: dictation.on ? t('Stop Dictating') : t('Dictate'),
			icon: 'lucide:mic',
			keys: t('Ctrl+Shift+Space', null, 'key'),
			description: tip('Speak into the text field that had the caret last; your words are written as you go'),
			separator: true,
			onclick: () => void toggleDictation()
		},
		{
			id: 'voice_note',
			label: voiceNote.phase === 'recording' ? t('Stop and Save the Voice Note') : t('Record Voice Note'),
			icon: 'lucide:audio-lines',
			description: tip('Record something said into the Voice Notes folder, its words saved beside it'),
			disabled: voiceNote.phase === 'starting' || voiceNote.phase === 'saving',
			onclick: () => void toggleVoiceNote()
		},
		{ id: 'preferences', label: t('Preferences…'), icon: 'lucide:settings', separator: true, onclick: () => openPreferences() }
	];
}

/** JIG's docs, shown in a Docs editor (docs/editors/docs.md#the-help-menu). */
const showDoc = async (ref: string) => (await import('#lib/editors/docs/docs.svelte.ts')).showDoc(ref);

/** Blender's Help: the docs, from the map, and the document of the editor under the pointer (the
    one used last, while the pointer is over the top bar), then What's New (128f), where Blender
    has its Release Notes. */
function helpItems(): MenuButtonItem[] {
	// One in the workspace shown: the last hovered may be another's, just after a switch.
	const ws = activeWorkspace();
	const area = ws && shownAreas(ws).find((a) => a.id === layout.hovered);
	const editor = area ? EDITORS[area.type] : null;
	return [
		{ id: 'docs', label: t('Docs'), icon: 'lucide:book-open', description: tip('JIG’s documentation, from the map of its pages'), onclick: () => void showDoc('docs/README.md') },
		{
			id: 'editor-docs',
			label: t('Docs for This Editor'),
			icon: 'lucide:book-marked',
			disabled: !editor,
			description: editor ? tip('The document for {editor}, the editor under the pointer', { editor: editor.label }) : tip('The document of the editor under the pointer'),
			onclick: () => editor && void showDoc(editor.doc)
		},
		{ id: 'whats-new', label: t('What’s New'), icon: 'lucide:sparkles', separator: true, onclick: openWhatsNew }
	];
}

export const topMenus = (): HeaderMenu[] => [
	{ id: 'jig', label: 'JIG', items: jigItems },
	{ id: 'file', label: t('File'), items: fileItems },
	{ id: 'edit', label: t('Edit'), items: editItems },
	{ id: 'help', label: t('Help'), items: helpItems }
];
