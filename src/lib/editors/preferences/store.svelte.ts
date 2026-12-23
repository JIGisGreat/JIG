/* The model store (docs/ai/models/model-store.md), as Preferences › AI › Models shows it: JIG's
   own models and image model files, the downloads not finished, and what a repository or link
   offers. A download's progress comes with its `models` change. */

import { KEY_HEADER, sessionKey } from '#lib/app/account/session-key.ts';
import { rpt } from '#lib/i18n/i18n.svelte.ts';
import { clientHeaders, onDataChange, report } from '#lib/app/engine.svelte.ts';
import { failure, message, type EngineMessage } from '#lib/app/errors.ts';
import type { LicenceTerms } from './licence-words.ts';

/** Where a model came from (docs/ai/models/model-store.md#where-a-model-came-from), kept beside it
	as it's added; null for one added before those were kept. */
export interface ModelOrigin {
	how: 'downloaded' | 'imported' | 'uploaded' | 'converted';
	/** The repository, Civitai model or link it came from (`hf.co/owner/repo`), or the file's
		path in the files folder (the folder's, converted), or its name when it was uploaded. */
	source: string;
	/** What Civitai calls it, with its version. */
	name: string | null;
	/** Its page. */
	link: string | null;
	/** The hub's commit. */
	revision: string | null;
	/** The day it was added, `YYYY-MM-DD`. */
	added: string;
	/** Each of its files, `path` where it was in the repository. */
	files: { file: string; path: string; sha256: string | null; size: number }[];
	card: { licence: string | null; base_model: string | null; description: string | null; trigger_words: string[] } | null;
	/** What its card says of its licence (docs/architecture/safeguards/generated-media.md#licences). */
	terms: LicenceTerms;
}

export interface LocalModel {
	name: string;
	/** Its file, in the models folder. */
	file: string;
	size: number;
	/** chat, embedding, or adapter (a LoRA). */
	kind: string;
	/** What it can do, in Ollama's words: completion or embedding, then tools, thinking and vision. */
	capabilities: string[];
	family: string;
	parameters: string;
	quantization: string;
	context_length: number | null;
	/** Whether the llama.cpp JIG pins loads its architecture (`family`), and whether it's an image
	    model's file, which llama.cpp never loads. */
	loads: boolean;
	image: boolean;
	loaded: boolean;
	origin: ModelOrigin | null;
	/** Its licence (docs/architecture/safeguards/generated-media.md#licences): its record's, or
	    unknown without one. */
	terms: LicenceTerms;
	/** The user's own, written on its card (docs/ai/models/model-store.md#notes); empty when there are
	 * none. */
	notes: string;
}

/** What an image model's file is, read from its header
 * (docs/ai/models/image-runtime.md#image-model-files). */
export interface ImageShape {
	/** Its folder and file, `vae/ae.safetensors`; its file alone when its kind isn't known. */
	name: string;
	size: number;
	/** The folder it belongs in, by its header: null when it's no kind JIG knows. */
	kind: string | null;
	/** Empty when it's no family JIG knows. */
	family: string;
	parameters: string;
	precision: string;
	/** Why its header can't be read, or why it can't be downloaded, and as its message. */
	error: string | null;
	error_said?: EngineMessage | null;
}

export interface ImageFile extends ImageShape {
	folder: string;
	/** It's in another kind's folder. */
	misplaced: boolean;
	loaded: boolean;
	origin: ModelOrigin | null;
	/** Its licence (docs/architecture/safeguards/generated-media.md#licences): its record's, or
	    unknown without one. */
	terms: LicenceTerms;
	notes: string;
}

/** Whether an image model's file runs here: on the GPU, there as fp8, partly on the CPU, all on
	the CPU (no GPU), or not at all. */
export interface ImagePlace {
	where: 'gpu' | 'fp8' | 'partly' | 'cpu' | 'none' | 'unknown';
}

export interface OfferedImage extends ImageShape {
	/** Its path in the repository, or its name on Civitai. */
	file: string;
	have: boolean;
	/** Had, and its file there isn't the one it was downloaded as: downloading replaces it. */
	changed: boolean;
	downloading: boolean;
	/** Null for a LoRA, and a file whose kind isn't known. */
	place: ImagePlace | null;
}

export interface ModelDownload {
	name: string;
	source: string;
	/** `download`: bytes of `total`; `check`: bytes checked of `total`; `convert`, `quantize`
	    and `projector`: a model downloaded to convert, thousandths of `total`. */
	step: 'download' | 'check' | 'convert' | 'quantize' | 'projector';
	done: number;
	total: number;
	running: boolean;
	error: string | null;
	error_said?: EngineMessage | null;
}

/** Whether it runs here: on the GPU (with the largest context that fits), partly on the CPU,
    all on the CPU (no GPU, or none of it on the GPU by its settings, with the context that fits
    in system memory), or not at all. */
export interface Fits {
	where: 'gpu' | 'partly' | 'cpu' | 'none' | 'unknown';
	context: number | null;
	whole: boolean;
}

/** Where it runs now, counting the models that could be unloaded as free, and where it would with
    the GPU to itself when other programs make a difference (`limited`). */
export interface Place extends Fits {
	limited: boolean;
	alone: Fits | null;
}

export interface Offered {
	name: string;
	size: number;
	files: string[];
	quantization: string;
	have: boolean;
	/** Had, and its file there isn't the one it was downloaded as: downloading replaces it. */
	changed: boolean;
	/** Had from before projectors were downloaded: downloading adds the one it can see with. */
	vision_missing: boolean;
	downloading: boolean;
	place: Place | null;
}

/** A quantization a model in safetensors can be converted to, and whether the model it makes,
    `<name>-<quantization>`, is had or downloading. */
export interface OfferedQuantization {
	name: string;
	/** What llama-quantize says of it: its size and loss on a model it was tried on. */
	about: string;
	/** It needs an importance matrix, which JIG doesn't make yet. */
	imatrix: boolean;
	/** The models it's meant for, when only some: trained ternary or binary, or a mixture of
	    experts trained in MXFP4. */
	meant?: 'low-bit' | 'mxfp4' | null;
	have: boolean;
	downloading: boolean;
}

/** A language model in safetensors, to download and convert (docs/ai/models/converting.md). */
export interface ConvertOffer {
	name: string;
	architecture: string;
	/** Why llama.cpp's converter can't convert it. */
	error: string | null;
	error_said?: EngineMessage | null;
	size: number;
	files: number;
	/** Its tokenizer or config names code of its own, which runs only when it's allowed. */
	own_code: boolean;
	code: string[];
	/** A vision model's: its projector is made too. */
	sees: boolean;
	/** A LoRA adapter's: the base model it's converted against. */
	adapter: { base: string } | null;
	default: string;
	quantizations: OfferedQuantization[];
}

export interface Browsed {
	source: string;
	link: boolean;
	model: { family: string; parameters: string; kind: string; capabilities: string[]; context_length: number | null; kv_per_token: number | null; loads: boolean; image: boolean } | null;
	header_error: string | null;
	header_error_said?: EngineMessage | null;
	models: Offered[];
	images: OfferedImage[];
	convert?: ConvertOffer | null;
	/** What its card says of its licence: Civitai's permissions, a hub repository's licence, or
	    unknown (docs/architecture/safeguards/generated-media.md#licences). */
	terms: LicenceTerms;
}

/** One of a chat model's settings (docs/ai/models/model-settings.md): how its value is written
    (`kind`), llama.cpp's default (null for Auto), and its value, null while it's the default. */
export interface ModelSetting {
	id: string;
	label: string;
	kind: 'choice' | 'int' | 'layers' | 'number' | 'switch' | 'text' | 'file' | 'model' | 'adapters';
	description: string;
	default: unknown;
	choices: { value: string; label: string }[];
	advanced: boolean;
	value: unknown;
	/** Flash Attention's: what it came to when the model last loaded, and the device that
	    couldn't run it. */
	found?: { on: boolean; device: string | null };
}

export interface Adapter {
	model: string;
	scale: number;
}

export const store = $state<{ models: LocalModel[]; images: ImageFile[]; downloads: ModelDownload[]; loaded: boolean; error: string | null }>({
	models: [],
	images: [],
	downloads: [],
	loaded: false,
	error: null
});

/** Whether the store has a model or image model file of this name. */
export const inStore = (name: string) => store.models.some((m) => m.name === name) || store.images.some((f) => f.name === name);

/** A model's source asked to be listed again in Add Model, from its details
    (docs/ai/models/model-store.md#where-a-model-came-from): Add Model takes it as it's shown. */
export const listing = $state<{ source: string | null }>({ source: null });

export async function loadStore(): Promise<void> {
	try {
		const res = await fetch('/api/store');
		if (!res.ok) throw await failure(res);
		const body = await res.json();
		store.models = body.models;
		store.images = body.images;
		store.downloads = body.downloads;
		store.error = null;
	} catch (e) {
		store.error = message(e);
	} finally {
		store.loaded = true;
	}
}

/** A change to the store; `say` is its error's sentence, given the error's text. */
async function send(method: string, path: string, say: (error: string) => string, body?: unknown): Promise<boolean> {
	try {
		const res = await fetch(path, {
			method,
			headers: body ? { 'content-type': 'application/json', ...clientHeaders } : clientHeaders,
			...(body ? { body: JSON.stringify(body) } : {})
		});
		if (!res.ok) throw await failure(res);
		await loadStore();
		return true;
	} catch (e) {
		report('error', say(message(e)));
		return false;
	}
}

/** What a repository or link offers, or why it can't be listed. */
export async function browse(source: string): Promise<Browsed | string> {
	try {
		const res = await fetch(`/api/store/browse?source=${encodeURIComponent(source)}`);
		if (!res.ok) throw await failure(res);
		return await res.json();
	} catch (e) {
		return message(e);
	}
}

const named = (name: string) => encodeURIComponent(name);

/** `own_code`: a model to convert may run its own code, which the user allowed after a warning. */
export const download = (source: string, file: string, own_code = false) => send('POST', '/api/store/downloads', (error) => rpt("Couldn't download {file}: {error}", { file, error }), { source, file, own_code });
export const resumeDownload = (name: string) => send('POST', `/api/store/downloads/${named(name)}/resume`, (error) => rpt("Couldn't go on downloading {name}: {error}", { name, error }));
export const stopDownload = (name: string) => send('POST', `/api/store/downloads/${named(name)}/stop`, (error) => rpt("Couldn't stop downloading {name}: {error}", { name, error }));
export const discardDownload = (name: string) => send('DELETE', `/api/store/downloads/${named(name)}`, (error) => rpt("Couldn't discard {name}: {error}", { name, error }));
export const importModel = (path: string) => send('POST', '/api/store/import', (error) => rpt("Couldn't add {path}: {error}", { path, error }), { path });
export const deleteModel = (name: string) => send('DELETE', `/api/store/models/${named(name)}`, (error) => rpt("Couldn't delete {name}: {error}", { name, error }));

/** A model's settings, or why they can't be read. */
export async function modelSettings(name: string): Promise<ModelSetting[] | string> {
	try {
		const res = await fetch(`/api/store/models/${named(name)}/settings`);
		if (!res.ok) throw await failure(res);
		return (await res.json()).settings;
	} catch (e) {
		return message(e);
	}
}

/** Change a model's settings, null putting one back to its default; a loaded model restarts with
    them. Whether they were changed. */
export const setModelSettings = (name: string, changes: Record<string, unknown>) =>
	send('PATCH', `/api/store/models/${named(name)}/settings`, (error) => rpt("Couldn't change {name}'s settings: {error}", { name, error }), changes);

/** Keep the user's notes on a model or image model file; empty takes them out. */
export const setModelNotes = (name: string, notes: string) =>
	send('PUT', '/api/store/notes', (error) => rpt("Couldn't keep the notes on {name}: {error}", { name, error }), { name, notes });

/** Upload a GGUF, safetensors or `.pth` file from this computer, written into the models folder as it comes; `onprogress`
    gets the fraction sent. XMLHttpRequest, since fetch can't say how much of a body is sent. */
export function uploadModel(file: File, onprogress: (fraction: number) => void): Promise<boolean> {
	return new Promise((resolve) => {
		const xhr = new XMLHttpRequest();
		xhr.open('PUT', `/api/store/upload?name=${encodeURIComponent(file.name)}`);
		for (const [k, v] of Object.entries(clientHeaders)) xhr.setRequestHeader(k, v);
		// Not `fetch`, so the session's key is sent here (`session-key.ts`).
		if (sessionKey()) xhr.setRequestHeader(KEY_HEADER, sessionKey());
		xhr.upload.onprogress = (e) => e.lengthComputable && onprogress(e.loaded / e.total);
		xhr.onload = async () => {
			if (xhr.status < 400) {
				await loadStore();
				return resolve(true);
			}
			let detail = `engine responded ${xhr.status}`;
			try {
				detail = JSON.parse(xhr.responseText).detail ?? detail;
			} catch {
				/* not JSON */
			}
			report('error', rpt("Couldn't upload {name}: {error}", { name: file.name, error: detail }));
			resolve(false);
		};
		xhr.onerror = () => {
			report('error', rpt("Couldn't upload {name}: the engine can't be reached", { name: file.name }));
			resolve(false);
		};
		xhr.send(file);
	});
}

// A download's progress comes with its change; anything else is read again, if shown.
onDataChange((c) => {
	if (!store.loaded) return;
	if (c.what === 'models' && c.download) {
		const d = c.download;
		const known = store.downloads.some((x) => x.name === d.name);
		if (known) store.downloads = store.downloads.map((x) => (x.name === d.name ? { ...x, ...d, running: true, error: null } : x));
		else void loadStore();
	} else if (c.what === 'models' || c.what === 'runtimes' || c.what === '*') void loadStore();
});
