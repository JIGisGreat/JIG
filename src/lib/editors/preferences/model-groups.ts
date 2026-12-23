/* JIG's models as Preferences › AI › Models shows them (docs/ai/models/model-store.md): a
   panel for each type, language models' kinds first and then the image model files' folders,
   and each model as a card's few facts. What its details show is ModelDetails'. */

import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { engineText } from '#lib/app/errors.ts';
import { size, tokens } from './fits.ts';
import { CAPABILITY, extras, imageKind, KIND_ICON, KIND_LABEL } from './model-words.ts';
import type { ImageFile, LocalModel } from './store.svelte.ts';

/** A fact in a card's bottom row: an icon and a few words, toned when it's news. */
export interface Fact {
	icon: string;
	text: string;
	tip?: string;
	tone?: 'ok' | 'warn';
}

/** One model as a card shows it: `key` is its name in the store (an image file's folder and
    file), `name` what the card shows, without the folder its panel says or the extension. */
export interface ModelEntry {
	key: string;
	name: string;
	icon: string;
	kind: string;
	/** Family and size, from the model's file: data, each shown on its own. */
	about: string[];
	facts: Fact[];
	tags: { label: string; tip: string }[];
	warn: { text: string; tip: string } | null;
	loaded: boolean;
}

export interface ModelGroup {
	id: string;
	icon: string;
	label: string;
	entries: ModelEntry[];
}

// The types' panels, in order: one is shown only when it has a model.
const GROUPS: { id: string; label: () => string }[] = [
	{ id: 'chat', label: () => t('Text') },
	{ id: 'embedding', label: () => t('Embedding') },
	{ id: 'adapter', label: () => t('Text Adapters (LoRA)') },
	{ id: 'diffusion_models', label: () => t('Image') },
	{ id: 'checkpoints', label: () => t('Image Checkpoints') },
	{ id: 'loras', label: () => t('Image LoRAs') },
	{ id: 'controlnet', label: () => t('ControlNets') },
	{ id: 'text_encoders', label: () => t('Text Encoders') },
	{ id: 'vae', label: () => t('VAEs') },
	{ id: 'clip_vision', label: () => t('Image Encoders') },
	{ id: 'upscale_models', label: () => t('Upscaling') },
	{ id: 'face_restorers', label: () => t('Face Restoring') },
	{ id: 'face_detectors', label: () => t('Face Detection') },
	{ id: 'depth_models', label: () => t('Depth') },
	{ id: 'background_models', label: () => t('Background Removal') },
	{ id: 'segment_models', label: () => t('Segmentation') },
	{ id: 'speech_models', label: () => t('Speech') },
	{ id: 'music_models', label: () => t('Music') },
	{ id: '3d_models', label: () => t('3D') },
	{ id: 'unknown', label: () => t('Unknown Kind') }
];

const groupIcon = (id: string) => KIND_ICON[id] ?? imageKind(id === 'unknown' ? null : id).icon;

/** A file's name without its folder and its model extension, for a card. */
export const shortName = (name: string) => name.slice(name.lastIndexOf('/') + 1).replace(/\.(gguf|safetensors|pth|pt|onnx)$/i, '');

const LOADED: Fact = { icon: 'lucide:circle-check', get text() { return t('Loaded'); }, tone: 'ok' };

/** A language model's warning: an image model's GGUF, or an architecture JIG's llama.cpp doesn't know. */
export function modelWarning(m: LocalModel): ModelEntry['warn'] {
	if (m.image) return { text: t("Can't be loaded"), tip: tip("An image model's file ({family}): JIG's llama.cpp loads only language models", { family: m.family }) };
	if (!m.loads) return { text: t("Can't be loaded yet"), tip: tip("Listed, but JIG's llama.cpp doesn't know its architecture, {family}, so it can't be used until a newer JIG runs it", { family: m.family }) };
	return null;
}

/** An image model file's warning: its header unread, in another kind's folder, or a family JIG doesn't know. */
export function imageWarning(f: ImageFile): ModelEntry['warn'] {
	if (f.error) {
		const said = engineText(f.error, f.error_said);
		return { text: said, tip: said };
	}
	if (f.misplaced) return { text: t('{kind}: it goes in {folder}/', { kind: imageKind(f.kind).label, folder: f.kind }), tip: tip('It’s in {folder}/, another kind’s folder', { folder: f.folder }) };
	if (f.kind && !f.family) return { text: t("A family JIG doesn't know"), tip: tip("Listed, but JIG can't load it") };
	return null;
}

function modelEntry(m: LocalModel): ModelEntry {
	const facts: Fact[] = [];
	if (m.quantization) facts.push({ icon: 'lucide:layers', text: m.quantization, tip: tip('Quantization') });
	facts.push({ icon: 'lucide:hard-drive', text: size(m.size), tip: tip('Size on disk') });
	if (m.context_length) facts.push({ icon: 'lucide:text', text: t('{n} context', { n: tokens(m.context_length) }), tip: tip('The context it was trained with') });
	if (m.loaded) facts.push(LOADED);
	return {
		key: m.name,
		name: m.name,
		icon: KIND_ICON[m.kind] ?? 'lucide:box',
		kind: KIND_LABEL[m.kind] ?? m.kind,
		about: [m.family, m.parameters].filter((s): s is string => !!s),
		facts,
		tags: extras(m.capabilities).map((c) => ({ label: CAPABILITY[c].label, tip: CAPABILITY[c].tooltip })),
		warn: modelWarning(m),
		loaded: m.loaded
	};
}

function imageEntry(f: ImageFile): ModelEntry {
	const k = imageKind(f.kind);
	const facts: Fact[] = [];
	if (f.precision) facts.push({ icon: 'lucide:layers', text: f.precision, tip: tip('Precision') });
	facts.push({ icon: 'lucide:hard-drive', text: size(f.size), tip: tip('Size on disk') });
	if (f.loaded) facts.push(LOADED);
	return {
		key: f.name,
		name: shortName(f.name),
		icon: k.icon,
		kind: k.label,
		about: [f.family, f.parameters].filter((s): s is string => !!s),
		facts,
		tags: [],
		warn: imageWarning(f),
		loaded: f.loaded
	};
}

/** The store's models in their types' panels, each sorted by name. */
export function groupModels(models: LocalModel[], images: ImageFile[]): ModelGroup[] {
	const by = new Map<string, ModelEntry[]>();
	const put = (id: string, e: ModelEntry) => (by.get(id) ?? by.set(id, []).get(id)!).push(e);
	for (const m of models) put(GROUPS.some((g) => g.id === m.kind) ? m.kind : 'unknown', modelEntry(m));
	for (const f of images) put(f.kind && GROUPS.some((g) => g.id === f.kind) ? f.kind : 'unknown', imageEntry(f));
	return GROUPS.filter((g) => by.has(g.id)).map((g) => ({
		id: g.id,
		icon: groupIcon(g.id),
		label: g.label(),
		entries: by.get(g.id)!.sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true }))
	}));
}
