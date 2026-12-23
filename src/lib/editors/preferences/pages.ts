/* Preferences' pages (docs/editors/preferences/README.md), in the order they're listed: what the
   editor draws on the left, and what the command palette offers (app/palette.svelte.ts). Each
   page's inner tabs name the sections (PrefSection ids) they hold, so a link to a section shows its
   tab (docs/editors/preferences/layout.md#links). */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { editorGroupOf, type EditorGroupId } from '#lib/app/editor-groups.ts';
import type { EditorType } from '#lib/app/layout.svelte.ts';

export type Category =
	'interface' | 'themes' | 'ai' | 'connections' | 'database' | 'environment' | 'paths' | 'save' | 'defaults' | 'imports' | 'keymap' | 'system' | 'account';

export interface PrefTabInfo {
	id: string;
	label: string;
	/** The sections it holds, by id; or, for tabs made from a list (the Keymap's), a test. */
	sections: string[] | ((section: string) => boolean);
}

export interface PrefPageInfo {
	id: Category;
	label: string;
	icon: string;
	/** Its inner tabs, the first shown until another is picked; none for a page of one. */
	tabs: PrefTabInfo[];
}

const tab = (id: string, label: () => string, sections: PrefTabInfo['sections']): PrefTabInfo => ({ id, get label() { return label(); }, sections });

/** The Keymap's tabs: the window's, then the editors' groups as the editor menus list them. */
const KEYMAP_GROUPS: { id: EditorGroupId; label: () => string }[] = [
	{ id: 'build', label: () => t('Build') },
	{ id: 'ai', label: () => t('AI') },
	{ id: 'organize', label: () => t('Organize') },
	{ id: 'data', label: () => t('Data') },
	{ id: 'media', label: () => t('Media') },
	{ id: 'system', label: () => t('System') }
];
// A canvas is no area's own kind, so it has no group: it's listed with what it builds.
const groupOf = (type: string): EditorGroupId => (type === 'canvas' ? 'build' : editorGroupOf(type as Exclude<EditorType, 'canvas'>));

export const PREF_PAGES: PrefPageInfo[] = [
	{ id: 'interface', get label() { return t('Interface'); }, icon: 'lucide:app-window', tabs: [
		tab('display', () => t('Display'), ['display', 'translation', 'web-pictures']),
		tab('window', () => t('Window'), ['home', 'status-bar', 'tray', 'notifications']),
		tab('sounds', () => t('Sounds'), ['sounds']),
		tab('editors', () => t('Editors'), ['open-editors', 'editors', 'per-editor']),
		tab('pies', () => t('Pies'), ['quick-menu'])
	] },
	{ id: 'themes', get label() { return t('Themes'); }, icon: 'lucide:palette', tabs: [
		tab('theme', () => t('Theme'), ['theme', 'maximized-area']),
		tab('background', () => t('Background'), ['background', 'per-editor-background', 'sign-in-background']),
		tab('node-editor', () => t('Node Editor'), ['node-editor'])
	] },
	{ id: 'ai', get label() { return t('AI'); }, icon: 'lucide:bot', tabs: [
		// A panel for each type of model, and the downloads (ModelsSection).
		tab('models', () => t('Models'), (section: string) => ['models', 'downloads', 'loading'].includes(section) || section.startsWith('models-')),
		tab('add-model', () => t('Add Model'), ['add-model']),
		tab('model-providers', () => t('Model Providers'), ['model-providers']),
		tab('default-models', () => t('Default Models'), ['default-models']),
		tab('model-profiles', () => t('Model Profiles'), ['model-profiles']),
		tab('agents', () => t('Agents'), ['agents', 'web-search'])
	] },
	{ id: 'connections', get label() { return t('Connections'); }, icon: 'lucide:at-sign', tabs: [
		tab('accounts', () => t('Accounts'), ['accounts']),
		tab('mcp', () => t('MCP'), ['mcp-servers', 'mcp-server']),
		tab('ssh-keys', () => t('SSH Keys'), ['ssh-keys', 'known-hosts', 'host-nicknames', 'trusted-signers'])
	] },
	{ id: 'database', get label() { return t('Database'); }, icon: 'lucide:database', tabs: [] },
	{ id: 'environment', get label() { return t('Environment'); }, icon: 'lucide:variable', tabs: [] },
	{ id: 'save', get label() { return t('Save & Load'); }, icon: 'lucide:save', tabs: [
		tab('saving', () => t('Saving'), ['auto-save']),
		tab('assets', () => t('Assets'), ['assets', 'asset-libraries'])
	] },
	{ id: 'paths', get label() { return t('File Paths'); }, icon: 'lucide:hard-drive', tabs: [
		tab('locations', () => t('Locations'), ['locations']),
		tab('cache-logs', () => t('Cache & Logs'), ['result-cache', 'log-files'])
	] },
	{ id: 'defaults', get label() { return t('Defaults'); }, icon: 'lucide:package-open', tabs: [
		tab('shipped', () => t('Shipped'), ['defaults']),
		tab('start-over', () => t('Start Over'), ['start-over'])
	] },
	{ id: 'imports', get label() { return t('Imports'); }, icon: 'lucide:package-check', tabs: [] },
	{ id: 'keymap', get label() { return t('Keymap'); }, icon: 'lucide:keyboard', tabs: [
		tab('window', () => t('Window'), ['window']),
		...KEYMAP_GROUPS.map((g) => tab(g.id, g.label, (section: string) => section !== 'window' && groupOf(section) === g.id))
	] },
	{ id: 'system', get label() { return t('System'); }, icon: 'lucide:cpu', tabs: [
		tab('about', () => t('About'), ['system', 'machine']),
		tab('runs', () => t('Runs'), ['runs']),
		tab('runtimes', () => t('Runtimes'), ['runtimes']),
		tab('containers', () => t('Containers'), ['containers'])
	] },
	{ id: 'account', get label() { return t('Account'); }, icon: 'lucide:user-round', tabs: [
		tab('signed-in', () => t('Signed In'), ['account', 'browsers']),
		tab('secrets', () => t('Secrets'), ['secrets']),
		tab('password', () => t('Password & Codes'), ['signing-in']),
		tab('api-tokens', () => t('API Tokens'), ['api-tokens']),
		tab('limits', () => t('Limits'), ['limits'])
	] }
];

/** Where pages and sections that moved went: an old link, or a Preferences left showing one,
    lands on the new place (E82a). */
const MOVED: Record<string, string> = {
	accounts: 'connections/accounts',
	mcp: 'connections/mcp-servers',
	'mcp/mcp-servers': 'connections/mcp-servers',
	'mcp/mcp-server': 'connections/mcp-server',
	'accounts/accounts': 'connections/accounts',
	'ai/connections': 'ai/model-providers',
	'ai/runtimes': 'system/runtimes'
};

export const pageInfo = (id: string): PrefPageInfo | undefined => PREF_PAGES.find((p) => p.id === id);

/** A link to Preferences, `page` or `page/section`, as it is now: null for a page there's none of. */
export function resolvePref(target: string): { page: Category; section?: string } | null {
	const to = MOVED[target] ?? target;
	const [page, section] = to.split('/', 2);
	if (!pageInfo(page)) return null;
	return { page: page as Category, section: section || undefined };
}

/** The tab of a page that holds a section, if it has tabs. */
export function tabOf(page: string, section: string): string | undefined {
	return pageInfo(page)?.tabs.find((tb) => (typeof tb.sections === 'function' ? tb.sections(section) : tb.sections.includes(section)))?.id;
}
