/* What a model is, in words and icons, for the store's cards (docs/ai/models/model-store.md):
   a language model's kind and what it can do, and an image model file's kind
   (docs/ai/models/image-runtime.md#image-model-files). */

import { size } from './fits.ts';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import type { ImageShape, LocalModel, ModelDownload } from './store.svelte.ts';

export const KIND_ICON: Record<string, string> = { chat: 'lucide:message-square', embedding: 'lucide:binary', adapter: 'lucide:puzzle' };
export const KIND_LABEL: Record<string, string> = {
    get chat() { return t('Chat'); },
    get embedding() { return t('Embedding'); },
    get adapter() { return t('Adapter (LoRA)'); }
};

// What a model can do beyond what its kind says: its chat template offers tools, or thinking,
// and its projector lets it see.
export const CAPABILITY: Record<string, { label: string; tooltip: string }> = {
    tools: { get label() { return t('Tools'); }, get tooltip() { return tip('Can use tools, so an agent can act'); } },
    thinking: { get label() { return t('Thinking'); }, get tooltip() { return tip('Can think before it answers'); } },
    vision: { get label() { return t('Vision'); }, get tooltip() { return tip('Can see pictures sent with a message'); } }
};
export const extras = (capabilities: string[]) => capabilities.filter((c) => c in CAPABILITY);

// What a model is, after its name: its quantization, parameters and size.
export const what = (m: LocalModel) => [m.parameters, m.quantization, size(m.size)].filter(Boolean).join(', ');

// An image model file's kind, by the folder its header says it goes in.
const IMAGE_KINDS: Record<string, { icon: string; label: string }> = {
    diffusion_models: { icon: 'lucide:sparkles', get label() { return t('Diffusion model'); } },
    text_encoders: { icon: 'lucide:type', get label() { return t('Text encoder'); } },
    vae: { icon: 'lucide:image', get label() { return t('VAE'); } },
    loras: { icon: 'lucide:puzzle', get label() { return t('LoRA'); } },
    checkpoints: { icon: 'lucide:package', get label() { return t('Checkpoint'); } },
    upscale_models: { icon: 'lucide:scaling', get label() { return t('Upscale model'); } },
    face_restorers: { icon: 'lucide:smile', get label() { return t('Face restorer'); } },
    face_detectors: { icon: 'lucide:scan-face', get label() { return t('Face detector'); } },
    depth_models: { icon: 'lucide:mountain', get label() { return t('Depth model'); } },
    background_models: { icon: 'lucide:scissors', get label() { return t('Background model'); } },
    segment_models: { icon: 'lucide:square-dashed-mouse-pointer', get label() { return t('Segment model'); } },
    speech_models: { icon: 'lucide:audio-lines', get label() { return t('Speech model'); } },
    music_models: { icon: 'lucide:music', get label() { return t('Music model'); } },
    '3d_models': { icon: 'lucide:shapes', get label() { return t('3D model'); } },
    clip_vision: { icon: 'lucide:scan-eye', get label() { return t('Image encoder'); } },
    controlnet: { icon: 'lucide:spline-pointer', get label() { return t('ControlNet'); } }
};
export const imageKind = (kind: string | null) => IMAGE_KINDS[kind ?? ''] ?? { icon: 'lucide:circle-help', label: t('A kind JIG doesn’t know') };
export const imageWhat = (f: ImageShape) => [f.family, f.parameters, f.precision, size(f.size)].filter(Boolean).join(', ');

/** A download's progress, in percent, and in words: whole for a tooltip, short for the button
    pressed, and how much of how much for its card. */
export function going(d: ModelDownload): { value: number; label: string; short: string; amount?: string } {
	const value = d.total ? Math.round((d.done / d.total) * 100) : 0;
	if (d.step === 'convert') return { value, label: t('Converting {name}', { name: d.name }), short: t('Converting {n}%', { n: value }) };
	if (d.step === 'quantize') return { value, label: t('Quantizing {name}', { name: d.name }), short: t('Quantizing {n}%', { n: value }) };
	if (d.step === 'projector') return { value, label: t("Converting {name}'s projector", { name: d.name }), short: t('Converting {n}%', { n: value }) };
	const values = { name: d.name, done: size(d.done), total: size(d.total) };
	if (d.step === 'check') return { value, label: t('Checking {name}: {done} of {total}', values), short: t('Checking {n}%', { n: value }) };
	return { value, label: t('Downloading {name}: {done} of {total}', values), short: t('{n}%', { n: value }), amount: t('{done} of {total}', values) };
}
