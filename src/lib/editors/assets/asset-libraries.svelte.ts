/* Asset libraries (docs/library/assets.md#asset-libraries): folders of assets besides this
   install's, set in Preferences › Save & Load, and Essentials, the defaults JIG ships. Their assets
   are browsed in the Resource Manager and offered in the Add menu, and never changed: a workflow
   or a prompt is linked by its library key (`lib@<library>:<workflow>:<group>`,
   `prompt@<library>:<id>`), and anything is appended, copied into this install. */

import { engineCall, engineCallOrThrow, onDataChange, report } from '#lib/app/engine.svelte.ts';
import { ApiError, message } from '#lib/app/errors.ts';
import type { Signature } from '#lib/app/sharing.svelte.ts';
import { rpt } from '#lib/i18n/i18n.svelte.ts';
import type { GroupInterface } from '#lib/graph/types.ts';
import { loadTemplates } from '#lib/app/layout.svelte.ts';
import { refreshSaved } from '#lib/graph/workflow.svelte.ts';

export interface AssetLibrary {
	id: string;
	name: string;
	path: string;
	/** Essentials: JIG's own, never changed or removed. */
	builtin: boolean;
	/** Whether its folder is there. */
	found: boolean;
	/** What in it couldn't be read. */
	problems: string[];
	/** Its packages that aren't read, for their signature: added or replaced since the user
	    allowed it, or signed by a key no longer trusted. Allowed by pointing it at its path again. */
	held: { file: string; signature: Signature }[];
	count: number;
}

/** An asset in a library, as the engine lists it. */
export interface LibraryItem {
	key: string;
	type: 'workflow' | 'prompt' | 'skill' | 'agent' | 'dashboard' | 'layout' | 'workspace';
	/** Its id in the library. */
	id: string;
	library: string;
	name: string;
	description: string;
	/** The library's catalogue id, which isn't this install's; `catalogue_path` is its path there. */
	catalogue: string | null;
	catalogue_path: string;
	tags: string[];
	author: string;
	licence: string;
	copyright: string;
	preview: string;
	icon?: string;
	workflow?: { id: string; name: string };
	group?: string;
	root?: boolean;
	usage?: string;
	interface?: GroupInterface;
}

export const assetLibraries = $state<{ list: AssetLibrary[]; items: LibraryItem[]; loaded: boolean }>({ list: [], items: [], loaded: false });

let loading: Promise<void> | null = null;

/** Read the libraries and their assets again: when one's set, and when the Resource Manager or
    the Add menu shows them, since a folder can change outside JIG. */
export function loadAssetLibraries(): Promise<void> {
	loading ??= (async () => {
		try {
			const got = await engineCall<{ libraries: AssetLibrary[]; assets: LibraryItem[] }>('GET', '/api/asset-libraries', undefined, { quiet: true });
			if (got) {
				assetLibraries.list = got.libraries;
				assetLibraries.items = got.assets;
			}
		} finally {
			assetLibraries.loaded = true;
			loading = null;
		}
	})();
	return loading;
}

onDataChange((c) => {
	if (c.what === 'libraries' || c.what === 'reset' || c.what === '*') void loadAssetLibraries();
});

/** A library by id. */
export const libraryNamed = (id: string | undefined) => assetLibraries.list.find((l) => l.id === id);

/** Whether a key is into a library. */
export const isLibraryKey = (key: string | null | undefined) => !!key && /^[a-z]+@/.test(key);

const url = (id: string) => `/api/asset-libraries/${encodeURIComponent(id)}`;

/** A library whose packages a trusted signer didn't all sign, waiting for the user to say
    whether to take it (docs/library/assets.md#asset-libraries): being added (`id` null) or
    pointed elsewhere, with each package's signature. Preferences asks (`LibraryTrustDialog`). */
export interface UntrustedLibrary {
	id: string | null;
	name: string;
	path: string;
	packages: { file: string; signature: Signature }[];
}

export const libraryTrust = $state<{ asking: UntrustedLibrary | null }>({ asking: null });

/** Add a library, or point one elsewhere, its packages checked by the engine: one a trusted
    signer didn't sign is asked about first, unless `allow_untrusted`. Whether it was set. */
async function setLibrary(id: string | null, name: string, path: string | undefined, allow_untrusted: boolean): Promise<boolean> {
	try {
		if (id === null) await engineCallOrThrow<AssetLibrary>('POST', '/api/asset-libraries', { name, path, allow_untrusted });
		else await engineCallOrThrow('PATCH', url(id), path === undefined ? { name } : { path, allow_untrusted });
		libraryTrust.asking = null;
		await loadAssetLibraries();
		return true;
	} catch (e) {
		if (e instanceof ApiError && e.code === 'untrusted' && path !== undefined) {
			libraryTrust.asking = { id, name, path, packages: e.info.packages as UntrustedLibrary['packages'] };
		} else {
			libraryTrust.asking = null;
			report('error', rpt("Couldn't set the asset library: {error}", { error: message(e) }));
		}
		return false;
	}
}

export const addAssetLibrary = (name: string, path: string, allow_untrusted = false) => setLibrary(null, name, path, allow_untrusted);

export async function changeAssetLibrary(id: string, change: { name?: string; path?: string }, allow_untrusted = false): Promise<void> {
	await setLibrary(id, change.name ?? '', change.path, allow_untrusted);
}

/** The library asked about, taken as it is, or tried again once its signers are trusted. */
export function answerLibrary(allow_untrusted: boolean): Promise<boolean> {
	const a = libraryTrust.asking;
	return a ? setLibrary(a.id, a.name, a.path, allow_untrusted) : Promise.resolve(false);
}

export async function removeAssetLibrary(id: string): Promise<void> {
	await engineCall('DELETE', url(id));
	await loadAssetLibraries();
}

/** Blender's Append: copy it into this install, with what it uses in its library. Its key here,
    or null. */
export async function appendAsset(item: LibraryItem): Promise<string | null> {
	const got = await engineCall<{ key: string }>('POST', '/api/asset-libraries/append', { key: item.key });
	if (!got) return null;
	if (item.type === 'workflow') await refreshSaved();
	if (item.type === 'workspace') await loadTemplates();
	report('info', rpt('Appended “{name}”', { name: item.name }));
	return got.key;
}
