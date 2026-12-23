/* The sounds' words (docs/editors/preferences/interface.md#sounds): each pack's name and what it's
   like, as uisfx names them, and each event's and interaction's, read in the language shown. */

import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import type { Pack } from './library.ts';
import type { Interaction, SoundEvent } from './prefs.ts';

/** A pack's name and what it sounds like. */
export function packWords(pack: Pack): { label: string; description: string } {
	switch (pack) {
		case 'minimal': return { label: t('Minimal', undefined, 'sound pack'), description: tip('Dry, precise, almost invisible') };
		case 'soft': return { label: t('Soft', undefined, 'sound pack'), description: tip('Rounded felt, warm and reassuring') };
		case 'glass': return { label: t('Glass', undefined, 'sound pack'), description: tip('Bright, crystalline and fine') };
		case 'arcade': return { label: t('Arcade', undefined, 'sound pack'), description: tip('Chunky pixels and cheerful voltage') };
		case 'mechanical': return { label: t('Mechanical', undefined, 'sound pack'), description: tip('Switches, relays and firm detents') };
		case 'organic': return { label: t('Organic', undefined, 'sound pack'), description: tip('Wood, water, breath and small stones') };
		case 'dreamy': return { label: t('Dreamy', undefined, 'sound pack'), description: tip('Airy blooms, soft light and slow sparkle') };
		case 'scifi': return { label: t('Sci-fi', undefined, 'sound pack'), description: tip('Clean holographic pings with a restrained digital shimmer') };
		case 'rubber': return { label: t('Rubber', undefined, 'sound pack'), description: tip('Elastic taps with a quick, friendly rebound') };
		case 'cinematic': return { label: t('Cinematic', undefined, 'sound pack'), description: tip('Deep impacts, polished tails and quiet scale') };
		case 'studio': return { label: t('Studio', undefined, 'sound pack'), description: tip('Precise editing with warm, cinematic restraint') };
		case 'zen': return { label: t('Zen', undefined, 'sound pack'), description: tip('Pure tones, dry wood and brief washi detail') };
	}
}

/** What an event is, as its switch says it. */
export function eventLabel(event: SoundEvent): string {
	switch (event) {
		case 'notification': return t('Notifications and reminders');
		case 'finished': return t('A run finished');
		case 'failed': return t('A run or automation failed');
		case 'reply': return t('An agent replied');
		case 'mail': return t('New mail');
		case 'approval': return t('An agent asks to use a tool');
		case 'download': return t('A download or conversion finished');
		case 'workflow': return t('A workflow plays a sound');
	}
}

/** What an interaction is, as its switch says it. */
export function interactionLabel(kind: Interaction): string {
	switch (kind) {
		case 'press': return t('Pressing buttons, tabs and menu items');
		case 'toggle': return t('Turning switches and check boxes');
		case 'menu': return t('Opening and closing menus and dialogs');
		case 'undo': return t('Undo and redo');
		case 'delete': return t('Deleting');
		case 'drag': return t('Dragging and dropping nodes');
		case 'snap': return t('Linking a socket, or a node into a link');
		case 'hover': return t('Pointing at a control');
	}
}
