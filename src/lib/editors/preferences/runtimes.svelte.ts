/* JIG's own runtimes, llama.cpp and PyTorch (docs/ai/models/runtime.md#installed-from-preferences),
   as Preferences › System › Runtimes shows them: what's installed, the build that suits this
   machine, and an install's progress, which the engine announces as `runtimes` changes. */

import { rpt } from '#lib/i18n/i18n.svelte.ts';
import { clientHeaders, onDataChange, report } from '#lib/app/engine.svelte.ts';
import { failure, type EngineMessage } from '#lib/app/errors.ts';

export interface RuntimeBuild {
	build: string;
	label: string;
	/** What it downloads, in bytes. */
	size: number;
}

export interface InstallProgress {
	build: string;
	label: string;
	/** `download`: bytes of `total`; `unpack`: archives of `total`. */
	step: 'download' | 'unpack';
	done: number;
	total: number;
}

export interface Runtime {
	id: string;
	label: string;
	/** What it runs, in a sentence. */
	description: string;
	/** What's installed: its build (b12445, 2.14.1), variant, label and size on disk; null for none. */
	installed: { build: string; variant: string; label: string; size: number; installed: string } | null;
	/** The build or release this JIG installs. */
	current: string;
	update: boolean;
	recommended: RuntimeBuild | null;
	why: string;
	/** Why, as its message (docs/architecture/i18n/engine.md#the-engines-messages). */
	why_said?: EngineMessage | null;
	builds: RuntimeBuild[];
	gpus: { name: string; vendor: string; total: number | null }[];
	driver: string | null;
	installing: InstallProgress | null;
	error: string | null;
	error_said?: EngineMessage | null;
	/** The models it has loaded: llama.cpp's workers, PyTorch's parts. */
	workers: number;
}

export const runtimes = $state<{ list: Runtime[]; loaded: boolean; error: string | null }>({
	list: [],
	loaded: false,
	error: null
});

export async function loadRuntimes(): Promise<void> {
	try {
		const res = await fetch('/api/runtimes');
		if (!res.ok) throw await failure(res);
		runtimes.list = (await res.json()).runtimes;
		runtimes.error = null;
	} catch (e) {
		runtimes.error = e instanceof Error ? e.message : String(e);
	} finally {
		runtimes.loaded = true;
	}
}

function put(r: Runtime): void {
	runtimes.list = runtimes.list.map((x) => (x.id === r.id ? r : x));
}

/** A change to a runtime; `say` is its error's sentence, given the error's text. */
async function send(method: string, path: string, say: (error: string) => string, body?: unknown): Promise<void> {
	try {
		const res = await fetch(path, {
			method,
			headers: body ? { 'content-type': 'application/json', ...clientHeaders } : clientHeaders,
			...(body ? { body: JSON.stringify(body) } : {})
		});
		if (!res.ok) throw await failure(res);
		if (method === 'POST') put(await res.json());
		else await loadRuntimes();
	} catch (e) {
		report('error', say(e instanceof Error ? e.message : String(e)));
	}
}

const url = (id: string) => `/api/runtimes/${encodeURIComponent(id)}`;

/** Start installing `build`, or the one that suits this machine. */
export const installRuntime = (id: string, build = '') => send('POST', `${url(id)}/install`, (error) => rpt("Couldn't install {name}: {error}", { name: id, error }), { build });
export const cancelInstall = (id: string) => send('POST', `${url(id)}/cancel`, (error) => rpt("Couldn't stop installing {name}: {error}", { name: id, error }));
export const removeRuntime = (id: string) => send('DELETE', url(id), (error) => rpt("Couldn't remove {name}: {error}", { name: id, error }));

/** Read it again, and say whether this JIG pins a newer build than the one installed. */
export async function checkForUpdate(id: string): Promise<void> {
	await loadRuntimes();
	const r = runtimes.list.find((x) => x.id === id);
	if (!r?.installed || runtimes.error) return;
	if (r.update) report('info', rpt('{name} {version} is ready to install: Update to {version}.', { name: r.label, version: r.current }));
	else report('info', rpt('{name} is up to date: {build} is the build this version of JIG installs.', { name: r.label, build: r.installed.build }));
}

// An install's progress comes with its change; anything else is read again, if shown.
onDataChange((c) => {
	if (!runtimes.loaded) return;
	if (c.what === 'runtimes' && c.progress) {
		const progress = c.progress;
		const id = c.runtime ?? 'llama.cpp';
		runtimes.list = runtimes.list.map((r) => (r.id === id ? { ...r, installing: progress, error: null } : r));
	} else if (c.what === 'runtimes' || c.what === '*') void loadRuntimes();
});
