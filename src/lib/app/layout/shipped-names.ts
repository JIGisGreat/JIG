/* The names of the workspaces JIG ships, in the language shown (docs/editors/window/workspaces.md#workspaces):
   a new install's tabs are named so as the window first loads the layout the engine wrote, and
   are the user's from then on, never translated again. A table of text, so each is a function
   (src/CLAUDE.md#translation); a name not here keeps its own. */

import { newName } from '#lib/i18n/i18n.svelte.ts';

const SHIPPED: Record<string, () => string> = {
	'3D': () => newName('3D'),
	Agents: () => newName('Agents'),
	Automation: () => newName('Automation'),
	Calendar: () => newName('Calendar'),
	Canvas: () => newName('Canvas'),
	Chat: () => newName('Chat'),
	Contacts: () => newName('Contacts'),
	Database: () => newName('Database'),
	Files: () => newName('Files'),
	Images: () => newName('Images'),
	Layout: () => newName('Layout'),
	Layouts: () => newName('Layouts'),
	Mail: () => newName('Mail'),
	Media: () => newName('Media'),
	Resources: () => newName('Resources'),
	Sites: () => newName('Sites'),
	Tasks: () => newName('Tasks'),
	Terminal: () => newName('Terminal'),
	Workflows: () => newName('Workflows')
};

/** A shipped workspace's name in the language shown; any other name as it is. */
export function shippedName(name: string): string {
	return Object.hasOwn(SHIPPED, name) ? SHIPPED[name]() : name;
}
