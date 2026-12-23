/* Media where values are shown (docs/nodes/media/recipes.md#playing-media): whether a value is
   Media, the Media a Preview showed last, for a Media Player that follows Previews as an Image
   Viewer follows them (docs/editors/video-player.md#what-it-shows), and a Preview's right-click,
   Open in Media Player. */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';

const isObj = (v: unknown): v is Record<string, unknown> => !!v && typeof v === 'object' && !Array.isArray(v);

/** Whether a value is a Media recipe, as a Preview's event carries it with no type: a source,
    pictures, recipes end to end, a sequence (docs/nodes/sequences.md#as-media) or sound made
    (docs/nodes/media/reading-and-editing.md#generating-sound), with its steps. */
export const isMediaValue = (v: unknown): v is Record<string, unknown> =>
	isObj(v) &&
	Array.isArray(v.steps) &&
	(typeof v.source === 'string' || Array.isArray(v.images) || Array.isArray(v.concat) || isObj(v.sequence) || isObj(v.generate));

/** What a recipe is called: its file's name, or what it's made of. */
export function mediaName(v: unknown): string {
	if (typeof v === 'string') return v.split(/[\\/]/).pop() || v;
	if (!isMediaValue(v)) return '';
	if (typeof v.source === 'string') return v.source.split(/[\\/]/).pop() || v.source;
	if (isObj(v.sequence)) return t('Sequence');
	if (isObj(v.generate)) return v.generate.kind === 'tone' ? t('Tone') : v.generate.kind === 'noise' ? t('Noise') : t('Silence');
	return Array.isArray(v.images) ? t('Pictures') : t('Joined media');
}

/** The Media a Preview showed last, in any workflow: its value, the Preview's engine path, and
    its workflow's name. */
export const lastMediaPreview = $state<{ value: unknown; node: string; workflow: string }>({ value: null, node: '', workflow: '' });

/** A Preview's value seen in a run: kept as `lastMediaPreview` when it's Media. */
export function previewedMedia(value: unknown, node: string, workflow: string): void {
	if (!isMediaValue(value)) return;
	lastMediaPreview.value = value;
	lastMediaPreview.node = node;
	lastMediaPreview.workflow = workflow;
}

/** A Preview's Media's right-click: nothing on a wall display, which has no Media Player to
    open it in. */
export const mediaItems = (value: unknown): MenuButtonItem[] => onWall() ? [] : [
	{
		id: 'player',
		label: t('Open in Media Player'),
		icon: 'lucide:clapperboard',
		onclick: () => void import('#lib/editors/video/video-space.svelte.ts').then((m) => m.openVideo(value))
	}
];
