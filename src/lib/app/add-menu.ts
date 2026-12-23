/* File › Add (docs/editors/window/commands.md#top-bar-menus): every kind of thing JIG makes,
   each made by its editor's own store, as that editor's New makes it, then opened where its
   list's Open opens it (`openers.ts`). The Resource Manager's New menu offers the kinds it
   lists from the same table (`makes`), each filed in the catalogue it shows and selected there.
   The editors' modules are imported as one is picked, so the window doesn't load them all; a
   workflow's, which the window has already, at once. */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { showWorkflow } from '#lib/graph/show-workflow.ts';
import { newBehaviour, newWorkflow } from '#lib/graph/workflow.svelte.ts';
import { newName, rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
import { simpleSiteAbout, webTemplateAbout } from '#lib/editors/sites/site-words.ts';
import { EDITORS } from './editors.ts';
import { report } from './engine.svelte.ts';
import { kindOf } from './kinds.ts';
import { KINDS } from './openers.ts';
import { inItsWorkspace } from './open-editor.svelte.ts';

/** One kind of thing made: `kind` is what opens it (`KINDS`), and `make` makes it in a
    catalogue, giving its key, or null once it's opened itself or wasn't made. */
export interface Make {
	id: string;
	kind: string;
	/** Its group in the menus, a separator between each. */
	group: number;
	label: () => string;
	/** What the Resource Manager's New menu calls it; the kinds it doesn't list have none. */
	new_label?: () => string;
	icon: () => string;
	about?: () => string;
	make: (catalogue: string | null) => Promise<string | null>;
}

type Layouts = 'widget' | 'layout' | 'web_template' | 'page_template' | 'page';

async function workflow(catalogue: string | null, behaviour: boolean): Promise<null> {
	const wf = behaviour ? await newBehaviour() : newWorkflow();
	if (catalogue) wf.doc.catalogue = catalogue;
	await showWorkflow(wf.id);
	return null;
}

async function layoutOf(type: Layouts, catalogue: string | null): Promise<string | null> {
	const { createOfType } = await import('#lib/editors/layout/layouts.svelte.ts');
	return (await createOfType(type, { catalogue }))?.key ?? null;
}

/** A skill or a prompt, moved into the catalogue once it's made. */
async function library(kind: 'skill' | 'prompt', catalogue: string | null): Promise<string | null> {
	const l = await import('#lib/editors/assets/library.svelte.ts');
	if (kind === 'skill') {
		const made = await l.createSkill();
		if (made && catalogue) await l.updateSkill(made, { catalogue });
		return made?.key ?? null;
	}
	const made = await l.createPrompt();
	if (made && catalogue) await l.updatePrompt(made, { catalogue });
	return made?.key ?? null;
}

/** A file picked in the file dialog, made into something by `take`; null when it's cancelled. */
function picked(request: { title: string; action: string; icon: string; extensions: string[] }, take: (path: string) => Promise<{ key: string } | null>): Promise<string | null> {
	return new Promise((done) => {
		void import('#lib/editors/files/file-dialog.svelte.ts').then(({ chooseFile }) => chooseFile({
			title: request.title,
			action: request.action,
			action_icon: request.icon,
			mode: 'open',
			extensions: request.extensions,
			onpick: async (path) => done((await take(path))?.key ?? null),
			oncancel: () => done(null)
		}));
	});
}

/** A font file on disk, added to its family's font (made in the catalogue), or to `font`. */
export async function addFont(catalogue: string | null, font = ''): Promise<string | null> {
	const { addFontFile, FONT_EXTENSIONS } = await import('#lib/editors/theme/fonts.svelte.ts');
	return picked({ title: t('Add Font'), action: t('Add'), icon: 'lucide:type', extensions: FONT_EXTENSIONS }, (path) => addFontFile(path, catalogue, font));
}

async function image(catalogue: string | null): Promise<string | null> {
	const { IMAGE_EXTENSIONS } = await import('#lib/editors/files/file-dialog.svelte.ts');
	const { importImage } = await import('#lib/editors/assets/images.svelte.ts');
	return picked({ title: t('Import Image'), action: t('Import'), icon: 'lucide:image-plus', extensions: IMAGE_EXTENSIONS }, (path) => importImage(path, catalogue));
}

/** A chat with the first pinned agent, or the first there is: shown, and saved by its first
    message, so there's nothing to open by key. */
async function chat(): Promise<string | null> {
	const { agents, loadAgents } = await import('#lib/editors/chat/agents.svelte.ts');
	if (!agents.loaded) await loadAgents();
	const agent = agents.list.find((a) => a.pinned) ?? agents.list[0];
	if (!agent) {
		report('info', rpt('There are no agents yet: make one in the Agents editor, or add JIG’s Assistant from a Chat editor.'), {}, 4000);
		return null;
	}
	await (await import('#lib/editors/chat/chats.svelte.ts')).showChat({ agent: agent.key });
	return null;
}

/** Every kind, in the menus' order and groups: workflows, agents', what's shown and published,
    what's planned, then files and where things are kept. */
export const makes: Make[] = [
	{ id: 'workflow', kind: 'workflow', group: 0, label: () => t('Workflow'), new_label: () => t('New Workflow'), icon: () => 'lucide:workflow', make: (c) => workflow(c, false) },
	{ id: 'behaviour', kind: 'behaviour', group: 0, label: () => t('Behaviour'), new_label: () => t('New Behaviour'), icon: () => 'lucide:bot-message-square', about: () => tip('A workflow agents run: a chat turn in, a reply out'), make: (c) => workflow(c, true) },

	{ id: 'agent', kind: 'agent', group: 1, label: () => t('Agent'), new_label: () => t('New Agent'), icon: () => 'lucide:bot', about: () => tip('A model with a system prompt and tools, on a behaviour'), make: async (catalogue) => (await (await import('#lib/editors/chat/agents.svelte.ts')).createAgent({ name: newName('New Agent'), catalogue }))?.key ?? null },
	{ id: 'skill', kind: 'skill', group: 1, label: () => t('Skill'), new_label: () => t('New Skill'), icon: () => 'lucide:book-open', about: () => tip('Instructions an agent loads when it needs them (a SKILL.md)'), make: (c) => library('skill', c) },
	{ id: 'prompt', kind: 'prompt', group: 1, label: () => t('Prompt'), new_label: () => t('New Prompt'), icon: () => 'lucide:message-square-quote', about: () => tip('Text you reuse, with {variables} filled in where it’s used', { variables: '{variables}' }), make: (c) => library('prompt', c) },
	{ id: 'chat', kind: 'chat', group: 1, label: () => t('Chat'), icon: () => EDITORS.chat.icon, about: () => tip('A conversation with your pinned agent, or the first there is'), make: chat },

	{ id: 'dashboard', kind: 'dashboard', group: 2, label: () => t('Dashboard'), new_label: () => t('New Dashboard'), icon: () => 'lucide:layout-dashboard', about: () => tip('A grid of workflow forms and widgets, with a background'), make: async (catalogue) => (await (await import('#lib/editors/dashboard/dashboards.svelte.ts')).createDashboard({ catalogue }))?.key ?? null },
	{ id: 'widget', kind: 'layout', group: 2, label: () => t('Widget'), new_label: () => t('New Widget'), icon: () => 'lucide:app-window', about: () => tip('A small interface of your own for dashboards, showing and running workflows'), make: (c) => layoutOf('widget', c) },
	{ id: 'layout', kind: 'layout', group: 2, label: () => t('Layout'), new_label: () => t('New Layout'), icon: () => 'lucide:presentation', about: () => tip('Pages of one size, a deck’s slides or a brochure’s, made into a PDF or pictures'), make: (c) => layoutOf('layout', c) },
	{ id: 'page_template', kind: 'layout', group: 2, label: () => t('Document Template'), new_label: () => t('New Document Template'), icon: () => 'lucide:panels-top-left', about: () => tip('What a Layout’s pages are based on, drawn under them: a background, a header, page numbers'), make: (c) => layoutOf('page_template', c) },
	{ id: 'page', kind: 'layout', group: 2, label: () => t('Page'), new_label: () => t('New Page'), icon: () => 'lucide:file', about: () => tip('A page of a site, published for people outside JIG to read'), make: (c) => layoutOf('page', c) },
	{ id: 'web_template', kind: 'layout', group: 2, label: () => t('Web Template'), new_label: () => t('New Web Template'), icon: () => 'lucide:layout-template', about: () => webTemplateAbout(), make: (c) => layoutOf('web_template', c) },
	{ id: 'site', kind: 'site', group: 2, label: () => t('Site'), icon: () => EDITORS.sites.icon, about: () => tip('Pages and posts published together at an address of their own'), make: async () => (await (await import('#lib/editors/sites/sites.svelte.ts')).createSite())?.key ?? null },
	{ id: 'simple_site', kind: 'site', group: 2, label: () => t('Simple Site'), icon: () => 'lucide:layout-template', about: () => simpleSiteAbout(), make: async () => (await (await import('#lib/editors/sites/sites.svelte.ts')).createSite('simple'))?.key ?? null },
	{ id: 'theme', kind: 'theme', group: 2, label: () => t('Theme'), new_label: () => t('New Theme'), icon: () => 'lucide:palette', about: () => tip('A whole look: colours in both sides, the palettes behind them, sizes, fonts and shadows'), make: async (catalogue) => (await (await import('#lib/editors/theme/themes.svelte.ts')).createTheme({ name: newName('New Theme'), catalogue }))?.key ?? null },

	{ id: 'task', kind: 'task', group: 3, label: () => t('Task'), icon: () => EDITORS.task.icon, about: () => tip('In the Inbox'), make: async () => {
		const { createTask, INBOX } = await import('#lib/editors/tasks/tasks.svelte.ts');
		return (await createTask({ title: newName('Task'), list: INBOX }))?.id ?? null;
	} },
	{ id: 'task_list', kind: 'task_list', group: 3, label: () => t('Task List'), icon: () => kindOf('task list').icon, make: async () => (await (await import('#lib/editors/tasks/task-lists.svelte.ts')).createList())?.id ?? null },
	{ id: 'event', kind: 'event', group: 3, label: () => t('Event'), icon: () => EDITORS.event.icon, about: () => tip('In the next hour, an hour long'), make: async () => (await (await import('#lib/editors/calendar/calendar.svelte.ts')).newEvent())?.id ?? null },
	{ id: 'automation', kind: 'automation', group: 3, label: () => t('Automation'), icon: () => kindOf('automation').icon, about: () => tip('A workflow run on its own: every day until you change when'), make: async () => (await (await import('#lib/editors/automations/automations.svelte.ts')).newAutomation())?.id ?? null },
	{ id: 'contact', kind: 'contact', group: 3, label: () => t('Contact'), icon: () => EDITORS.contact.icon, make: async () => (await (await import('#lib/editors/contacts/contacts.svelte.ts')).newContact())?.id ?? null },

	{ id: 'text', kind: 'text', group: 4, label: () => t('Text'), icon: () => EDITORS.text.icon, about: () => tip('An empty text, saved where you choose'), make: async () => {
		const { showNewText } = await import('#lib/editors/text/texts.svelte.ts');
		await inItsWorkspace(showNewText);
		return null;
	} },
	{ id: 'image', kind: 'image', group: 4, label: () => t('Image…'), new_label: () => t('Import Image…'), icon: () => 'lucide:image-plus', about: () => tip('A picture kept as a resource, cleaned up and made WebP; or drop one here from your computer'), make: image },
	{ id: 'font', kind: 'font', group: 4, label: () => t('Font…'), new_label: () => t('Add Font…'), icon: () => 'lucide:type', about: () => tip('A font file, TTF, OTF, WOFF or WOFF2, added to its family’s font for themes to use; or drop one here from your computer'), make: (c) => addFont(c) },
	{ id: 'collection', kind: 'collection', group: 4, label: () => t('Collection'), icon: () => 'lucide:box', about: () => tip('In the window’s project, and made active'), make: async () => (await (await import('./collections.svelte.ts')).newCollection(null))?.key ?? null },
	{ id: 'project', kind: 'project', group: 4, label: () => t('Project'), icon: () => kindOf('project').icon, about: () => tip('A new project, with the window put in it'), make: async () => {
		await (await import('./project.svelte.ts')).newProject();
		return null;
	} }
];

/** Open what was made where its kind opens: a site in the Sites editor, the rest as Find
    Anything's results of their kind open. */
function open(m: Make, key: string): Promise<void> {
	return inItsWorkspace(async () => {
		if (m.kind === 'site') return (await import('#lib/editors/sites/sites-view.svelte.ts')).showSite(key);
		// A layout of any type is made to be built: in Edit mode, as the Layout Editor's New opens it.
		if (m.kind === 'layout') return (await import('#lib/editors/layout/layouts.svelte.ts')).showLayout(key, true);
		await KINDS[m.kind]?.open({ kind: m.kind, key, id: key, name: '' });
	});
}

/** Menu items for some of the kinds, a separator between groups. */
export function makeItems(of: Make[], item: (m: Make) => MenuButtonItem): MenuButtonItem[] {
	return of.map((m, i) => ({ ...item(m), separator: i > 0 && of[i - 1].group !== m.group }));
}

/** File › Add: each kind made and opened, in a workspace that shows its editor when the one in
    front doesn't, rather than taking one of its areas. */
export const addItems = (): MenuButtonItem[] =>
	makeItems(makes, (m) => ({
		id: m.id,
		label: m.label(),
		icon: m.icon(),
		description: m.about?.(),
		onclick: () => void m.make(null).then((key) => (key ? open(m, key) : undefined))
	}));
