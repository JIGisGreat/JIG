/** Each kind of thing a package carries, as the editor names and draws it: the Import dialog,
    what can act, the Imports list, the message after an import and the Resource Manager's users
    (docs/library/sharing/README.md). Found by the engine's singular (`sharing.SINGULAR`) or by its
    kind, the plural (`workflows`, `tasks`). Its words are wrapped a kind at a time, since a key is
    written out (docs/architecture/i18n/keys.md#keys). */

import { t } from '#lib/i18n/i18n.svelte.ts';

export interface Kind {
	/** “1 workflow”, “2 workflows”. */
	count(n: number): string;
	/** In a sentence: “workflow”. */
	readonly name: string;
	/** In a list's Kind column: “Task List”. */
	readonly label: string;
	icon: string;
}

type Words = [count: (n: number) => string, name: () => string, label: () => string];

const kinds: [plural: string, one: string, icon: string, words: Words][] = [
	['workflows', 'workflow', 'lucide:workflow', [(n) => t(['{n} workflow', '{n} workflows'], { n }), () => t('workflow'), () => t('Workflow')]],
	['prompts', 'prompt', 'lucide:message-square-quote', [(n) => t(['{n} prompt', '{n} prompts'], { n }), () => t('prompt'), () => t('Prompt')]],
	['skills', 'skill', 'lucide:book-open', [(n) => t(['{n} skill', '{n} skills'], { n }), () => t('skill'), () => t('Skill')]],
	['agents', 'agent', 'lucide:bot', [(n) => t(['{n} agent', '{n} agents'], { n }), () => t('agent'), () => t('Agent')]],
	['fonts', 'font', 'lucide:type', [(n) => t(['{n} font', '{n} fonts'], { n }), () => t('font'), () => t('Font')]],
	['themes', 'theme', 'lucide:palette', [(n) => t(['{n} theme', '{n} themes'], { n }), () => t('theme'), () => t('Theme')]],
	['layouts', 'layout', 'lucide:app-window', [(n) => t(['{n} layout', '{n} layouts'], { n }), () => t('layout'), () => t('Layout')]],
	['dashboards', 'dashboard', 'lucide:layout-dashboard', [(n) => t(['{n} dashboard', '{n} dashboards'], { n }), () => t('dashboard'), () => t('Dashboard')]],
	['automations', 'automation', 'lucide:alarm-clock', [(n) => t(['{n} automation', '{n} automations'], { n }), () => t('automation'), () => t('Automation')]],
	['tasks', 'task list', 'lucide:list-checks', [(n) => t(['{n} task list', '{n} task lists'], { n }), () => t('task list'), () => t('Task List')]],
	['workspaces', 'workspace', 'lucide:layout-template', [(n) => t(['{n} workspace', '{n} workspaces'], { n }), () => t('workspace'), () => t('Workspace')]],
	['projects', 'project', 'lucide:folder-kanban', [(n) => t(['{n} project', '{n} projects'], { n }), () => t('project'), () => t('Project')]],
	['calendars', 'calendar', 'lucide:calendar', [(n) => t(['{n} calendar', '{n} calendars'], { n }), () => t('calendar'), () => t('Calendar')]],
	['contacts', 'address book', 'lucide:contact', [(n) => t(['{n} address book', '{n} address books'], { n }), () => t('address book'), () => t('Address Book')]],
	['sites', 'site', 'lucide:globe', [(n) => t(['{n} site', '{n} sites'], { n }), () => t('site'), () => t('Site')]],
	['database', 'database', 'lucide:database', [(n) => t(['{n} database', '{n} databases'], { n }), () => t('database'), () => t('Database')]]
];

const KINDS = new Map<string, Kind>();
for (const [plural, one, icon, [count, name, label]] of kinds) {
	const kind: Kind = { count, get name() { return name(); }, get label() { return label(); }, icon };
	KINDS.set(plural, kind);
	KINDS.set(one, kind);
}

/** A kind's words and icon; one JIG doesn't know is named as it's given, with a box. */
export function kindOf(k: string): Kind {
	return KINDS.get(k) ?? { count: (n) => `${n} ${k}`, name: k, label: k, icon: 'lucide:box' };
}
