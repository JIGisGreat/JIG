/* Models as the Agents editor shows them (docs/editors/agents.md): which are loaded now,
   for the green dot beside an agent, and one model's details and memory for the sidebar. Loaded
   models are read every few seconds while something shows them (`followLoaded`). */

import { locale } from '#lib/i18n/i18n.svelte.ts';
import { failure } from '#lib/app/errors.ts';
import { knownDefaults } from '#lib/graph/models.svelte.ts';
import type { ModelOrigin } from '#lib/editors/preferences/store.svelte.ts';

export interface LoadedModel {
	name: string;
	/** Its model value: its connection's id and its name. */
	value: string;
	/** Bytes in memory, and how many of them are in VRAM. */
	size: number;
	vram: number;
	context: number | null;
	/** When it's unloaded. */
	until: string | null;
}

export interface Gpu {
	name: string;
	vendor: string;
	total: number;
	used: number;
	free: number;
	/** Apple's, whose memory is the system's: the two are one pool. */
	unified?: boolean;
}

/** `Operations.model_info`. */
export interface ModelInfo {
	model: string;
	/** Its model value, and its connection's name. */
	value: string;
	connection: string;
	/** Its connection's kind (`jig`, `ollama`, an online service's). */
	kind: string;
	/** On disk. */
	size: number;
	family: string;
	parameters: string;
	quantization: string;
	format: string;
	/** What it can do (`tools`, `vision`…); null when its connection doesn't say, as an online
	    service's doesn't. */
	capabilities: string[] | null;
	/** What it was trained for. */
	context_length: number | null;
	/** KV cache: bytes per token of context, and bytes that don't grow with it, at its type
	    (`f16`, or the model's settings', `q8_0`, keys' and values' apart as `q8_0/q4_0`). */
	kv_per_token: number | null;
	kv_fixed: number | null;
	kv_type: string | null;
	/** Its weights on the GPU, by its settings: all but the token embeddings for one of JIG's. */
	gpu_size: number;
	loaded: { size: number; vram: number; ram: number; context: number | null; until: string | null } | null;
	/** Where one of JIG's came from (docs/ai/models/model-store.md#where-a-model-came-from). */
	origin: ModelOrigin | null;
	/** The user's notes on one of JIG's, from its card in Preferences; empty when there are none. */
	notes: string;
	/** Its connection runs on the engine's machine (Preferences › AI). */
	local: boolean;
	gpus: Gpu[] | null;
	memory: { total: number; available: number } | null;
	/** The largest context that fits beside the model, in the GPU and system memory, counting the
	    other models that could be unloaded as free; `alone`, with the GPU to itself, when other programs make a
	    difference (`limited`). */
	fit: (Fit & { alone: Fit; limited: boolean }) | null;
	/** The GPU memory the other models loaded on this machine hold. */
	other_models: number;
	why_no_fit?: string;
}

/** The GPU's memory as the sidebar's bar: parts that add up to its total, other programs, other
    models loaded on this machine (left out when there are none), this model (what it holds once
    loaded, its weights on the GPU before) and free; past its end, what of the model is in system
    memory (`spill`): once it's loaded, what isn't in VRAM, and before, its weights its settings
    keep on the CPU and those that don't fit on the GPU. In Apple's one pool (`one`) all of the
    model is counted in it, and none spills, as it's the same memory. */
export function memoryBar(ok: ModelInfo) {
	if (!ok.gpus?.length) return null;
	const one = ok.gpus.some((g) => g.unified);
	const total = ok.gpus.reduce((n, g) => n + g.total, 0);
	const used = ok.gpus.reduce((n, g) => n + g.used, 0);
	const loaded = ok.loaded ? ok.loaded.vram + (one ? ok.loaded.ram : 0) : 0;
	const models = Math.min(total, Math.max(0, Math.min(ok.other_models, used - loaded)));
	const others = Math.min(total - models, Math.max(0, used - loaded - models));
	const own = Math.min(total - others - models, loaded || (one ? ok.size : ok.gpu_size));
	const parts = [
		{ key: 'others', size: others },
		{ key: 'models', size: models },
		{ key: 'own', size: own },
		{ key: 'free', size: total - others - models - own },
	].filter((g) => g.key !== 'models' || g.size);
	const spill = one ? 0 : ok.loaded ? ok.loaded.ram : Math.max(0, ok.size - own);
	return { total, one, parts, spill, names: ok.gpus.map((g) => g.name).join(', ') };
}

export interface Fit {
	budget: number;
	context: number;
	whole: boolean;
	weights_fit: boolean;
	/** All of it on the CPU, without a GPU or by its settings: counted in system memory alone. */
	on_cpu: boolean;
	/** Where the context is limited: the GPU, or system memory, where part of it is kept. */
	limit: 'gpu' | 'ram' | null;
}

export const models = $state<{ loaded: LoadedModel[]; error: string | null }>({ loaded: [], error: null });

/** `qwen3` is `qwen3:latest`. */
export function sameModel(a: string, b: string): boolean {
	const norm = (n: string) => {
		n = n.trim();
		return n.split('/').pop()!.includes(':') ? n : `${n}:latest`;
	};
	return !!a && !!b && norm(a) === norm(b);
}

/** The loaded model a model value names: one with its connection's id, or a bare name; empty,
    the default chat model. */
export function loadedModel(value: string | null | undefined): LoadedModel | undefined {
	const v = value?.trim() || knownDefaults().chat;
	if (!v) return undefined;
	return models.loaded.find((m) => {
		const own = m.value.slice(0, m.value.length - m.name.length);
		return v.startsWith(own) ? sameModel(m.name, v.slice(own.length)) : sameModel(m.name, v);
	});
}

const EVERY = 10_000;
let following = 0;
let timer: ReturnType<typeof setInterval> | undefined;

export async function refreshLoaded(): Promise<void> {
	try {
		const res = await fetch('/api/models/loaded');
		const body = await res.json();
		if (!res.ok) throw await failure(res, body);
		models.loaded = body.models;
		models.error = null;
	} catch (e) {
		models.loaded = [];
		models.error = e instanceof Error ? e.message : String(e);
	}
}

/** Keep `models.loaded` current while the caller shows it; returns the stop function, for an
    `$effect`. */
export function followLoaded(): () => void {
	if (following++ === 0) {
		void refreshLoaded();
		timer = setInterval(refreshLoaded, EVERY);
	}
	return () => {
		if (--following === 0) clearInterval(timer);
	};
}

/** A model's details and memory, or why they can't be had; empty, the default chat model's. */
export async function modelInfo(model: string): Promise<ModelInfo | { error: string }> {
	try {
		const res = await fetch(`/api/models/info?model=${encodeURIComponent(model)}`);
		const body = await res.json();
		if (!res.ok) return { error: (await failure(res, body)).message };
		return body as ModelInfo;
	} catch (e) {
		return { error: e instanceof Error ? e.message : String(e) };
	}
}

/** Tokens in words: "262k", "1.5k", "800". */
export function tokens(n: number | null | undefined): string {
	if (n == null) return '—';
	const digits = n >= 1000 && n < 10_000 ? 1 : n >= 1_000_000 && n < 10_000_000 ? 1 : 0;
	return new Intl.NumberFormat(locale(), { notation: 'compact', maximumFractionDigits: digits }).format(n);
}
