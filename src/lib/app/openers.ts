/* Opening what Find Anything finds, as each kind's own list opens it (a file where the File
   Browser opens it): the command palette's results (`palette-found.svelte.ts`) and what a
   workflow shows (`show.ts`, docs/architecture/operations/window.md#show). The editors' modules are
   imported as one is opened, so the window doesn't load them all. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { EDITORS } from './editors.ts';
import { kindOf } from './kinds.ts';
import { setProject } from './project.svelte.ts';
import type { Playback } from '#lib/editors/video/playback.ts';

/** One of Find Anything's results, or what Show shows. */
export interface Found {
	kind: string;
	key: string;
	id: string;
	name: string;
	/** Find Anything's; Show's has none. */
	description?: string;
	icon?: string;
	/** A file's or folder's. */
	path?: string;
	extension?: string;
	mime?: string;
}

/** A workflow's own notification (docs/architecture/operations/window.md#notify): kept in the tray,
    or a toast alone. `wants` names the automation whose Show it offers instead. */
export interface Notice {
	title: string;
	text: string;
	/** An Iconify name; empty for a bell. */
	icon: string;
	/** What clicking it shows, as Show has it. */
	show: Found | null;
	/** Who told: a run's automation or workflow; empty for a request's. */
	from: string;
	at: number;
	wants?: string;
	/** The sound it makes (docs/editors/window/tray.md#sounds): empty for a notification's, `none`, or
	    one of the library's; left out by one from before sounds. */
	sound?: string;
}

/** What the engine asks a window to do (`show.ts`, `tray/`, `sounds/events.ts`,
    `playing-media.svelte.ts`): sent to every window, `window` naming the tab it's for (none for
    every one: a toast's alone, a sound's, Media's). */
export type WindowEvent =
	| { type: 'show'; window: string; target: Found }
	| { type: 'notify'; window: string | null; notice: Notice }
	| { type: 'sound'; window: string | null; sound: string }
	| { type: 'media'; window: string | null; name: string; playback: Playback };

export interface Kind {
	icon: () => string;
	one: () => string;
	many: () => string;
	open: (r: Found) => Promise<unknown> | void;
}

/** The kinds Find Anything finds, each drawn and opened as its own list draws and opens it. */
export const KINDS: Record<string, Kind> = {
	workflow: { icon: () => kindOf('workflow').icon, one: () => t('workflow'), many: () => t('Workflows'), open: async (r) => (await import('#lib/graph/show-workflow.ts')).showWorkflow(r.id) },
	behaviour: { icon: () => 'lucide:bot-message-square', one: () => t('behaviour'), many: () => t('Behaviours'), open: async (r) => (await import('#lib/graph/show-workflow.ts')).showWorkflow(r.id) },
	agent: { icon: () => kindOf('agent').icon, one: () => t('agent'), many: () => t('Agents'), open: async (r) => (await import('#lib/editors/agents/show.ts')).showAgent(r.key) },
	skill: { icon: () => kindOf('skill').icon, one: () => t('skill'), many: () => t('Skills'), open: async (r) => (await import('#lib/editors/agents/show.ts')).showSkill(r.key) },
	prompt: { icon: () => kindOf('prompt').icon, one: () => t('prompt'), many: () => t('Prompts'), open: async (r) => (await import('#lib/editors/agents/show.ts')).showPrompt(r.key) },
	dashboard: { icon: () => kindOf('dashboard').icon, one: () => t('dashboard'), many: () => t('Dashboards'), open: async (r) => (await import('#lib/editors/dashboard/dashboards.svelte.ts')).showDashboard(r.key) },
	layout: { icon: () => kindOf('layout').icon, one: () => t('layout'), many: () => t('Layouts'), open: async (r) => (await import('#lib/editors/layout/layouts.svelte.ts')).showLayout(r.key) },
	theme: { icon: () => kindOf('theme').icon, one: () => t('theme'), many: () => t('Themes'), open: async (r) => (await import('#lib/editors/theme/theme-view.svelte.ts')).showTheme(r.key) },
	font: { icon: () => kindOf('font').icon, one: () => t('font'), many: () => t('Fonts'), open: async (r) => (await import('#lib/editors/assets/show-resource.svelte.ts')).showResource(r.key) },
	image: { icon: () => 'lucide:image', one: () => t('image'), many: () => t('Images'), open: async (r) => void ((await import('#lib/graph/images.svelte.ts')).imageView.shown = r.key) },
	chat: { icon: () => EDITORS.chat.icon, one: () => t('chat'), many: () => t('Chats'), open: async (r) => (await import('#lib/editors/chat/chats.svelte.ts')).showChat(r.id) },
	task_list: { icon: () => kindOf('task list').icon, one: () => t('task list'), many: () => t('Task Lists'), open: async (r) => (await import('#lib/editors/tasks/tasks-view.svelte.ts')).showTaskList(r.id) },
	task: { icon: () => EDITORS.task.icon, one: () => t('task'), many: () => t('Tasks'), open: async (r) => (await import('#lib/editors/tasks/task-space.ts')).showTask(r.id) },
	event: { icon: () => EDITORS.event.icon, one: () => t('event'), many: () => t('Events'), open: async (r) => (await import('#lib/editors/calendar/event-space.ts')).showEventPage(r.id) },
	contact: { icon: () => EDITORS.contact.icon, one: () => t('contact'), many: () => t('Contacts'), open: async (r) => (await import('#lib/editors/contacts/contact-space.ts')).showContactPage(r.id) },
	automation: { icon: () => kindOf('automation').icon, one: () => t('automation'), many: () => t('Automations'), open: async (r) => (await import('#lib/editors/calendar/calendar.svelte.ts')).showAutomation(r.id) },
	project: { icon: () => kindOf('project').icon, one: () => t('project'), many: () => t('Projects'), open: (r) => setProject(r.key) },
	collection: { icon: () => 'lucide:box', one: () => t('collection'), many: () => t('Collections'), open: async (r) => (await import('#lib/editors/assets/resource-view.svelte.ts')).showCollection(r.key) },
	doc: { icon: () => EDITORS.docs.icon, one: () => t('doc'), many: () => t('Docs'), open: async (r) => (await import('#lib/editors/docs/docs.svelte.ts')).showDoc(r.id) },
	folder: { icon: () => 'lucide:folder', one: () => t('folder'), many: () => t('Folders'), open: async (r) => (await import('#lib/editors/files/files.svelte.ts')).showInFileBrowser(r.key, true) },
	file: { icon: () => 'lucide:file', one: () => t('file'), many: () => t('Files'), open: openFile }
};

/** A file opened as the File Browser opens it: a text in a Text Editor, a spreadsheet in a
    Spreadsheet editor, a PDF in a Document Viewer, a picture in an Image Viewer, video or sound
    in a Media Player, a sequence in a Video Sequencer, a 3D file in a 3D Viewer, anything else
    shown in its folder. A
    collection's files in the Resource Manager too. */
export async function openFile(r: Found): Promise<void> {
	const f = await import('#lib/editors/files/files.svelte.ts');
	const entry = { kind: 'file' as const, name: r.name, extension: r.extension ?? '', mime: r.mime ?? '' };
	const sheets = await import('#lib/editors/spreadsheet/sheets.svelte.ts');
	const docs = await import('#lib/editors/document/documents.svelte.ts');
	const view3d = await import('#lib/editors/view3d/view3d-space.svelte.ts');
	if (view3d.isGeometryPath(r.key)) await view3d.openViewable(r.key);
	else if (f.isText(entry)) await f.openInTextEditor(r.key);
	else if (sheets.isSpreadsheet(entry)) await sheets.openSpreadsheet(r.key);
	else if (docs.isDocument(entry)) await docs.openDocument(r.key, (await import('#lib/editors/files/pdf-view.ts')).isPdf(entry));
	else {
		const pictures = await import('#lib/editors/image/image-space.svelte.ts');
		const media = await import('#lib/editors/video/video-space.svelte.ts');
		const sequences = await import('#lib/editors/sequencer/sequencer-space.svelte.ts');
		if (sequences.isSequencePath(r.key)) await sequences.openSequence(r.key);
		else if (pictures.isPicturePath(r.key)) await pictures.openImage(r.key);
		else if (media.isMediaPath(r.key)) await media.openVideo(r.key);
		else await f.showInFileBrowser(r.key, false);
	}
}

/** A file named by its path, whole or from the files folder, opened as the File Browser opens
    it: a chat's attachment. */
export async function openFileAt(path: string): Promise<void> {
	const f = await import('#lib/editors/files/files.svelte.ts');
	const whole = await f.wholePath(path);
	const name = f.baseName(whole);
	const dot = name.lastIndexOf('.');
	await openFile({ kind: 'file', key: whole, id: whole, name, extension: dot > 0 ? name.slice(dot + 1).toLowerCase() : '' });
}
