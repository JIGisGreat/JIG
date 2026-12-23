/* The sound library (docs/editors/window/tray.md#sounds): uisfx.com's twelve packs, each with the
   same 78 sounds, its MP3s copied into `static/sounds/<pack>/<sound>.mp3` (the version taken is
   in `static/sounds/README.md`). A pack is chosen in Preferences › Interface › Sounds; a sound is
   named the same in every pack. No runes and no text, so it's tested on its own. */

/** The packs, in uisfx's order. Their names are `words.ts`'. */
export const PACKS = ['minimal', 'soft', 'glass', 'arcade', 'mechanical', 'organic', 'dreamy', 'scifi', 'rubber', 'cinematic', 'studio', 'zen'] as const;
export type Pack = (typeof PACKS)[number];

export const DEFAULT_PACK: Pack = 'mechanical';

/** Every sound a pack has, by uisfx's name, in its order (input, selection, editing, navigation,
    movement, communication, feedback, progress, loops, media, system, reward, commerce). */
export const SOUNDS = [
	'hover', 'press', 'release', 'double-click', 'focus', 'long-press',
	'select', 'deselect', 'toggle-on', 'toggle-off', 'check', 'uncheck',
	'delete', 'cancel', 'undo', 'redo', 'copy', 'paste',
	'open', 'close', 'back', 'forward', 'expand', 'collapse',
	'drag-start', 'drop', 'snap', 'swipe', 'reorder', 'invalid-drop',
	'send', 'receive', 'notification', 'mention', 'typing', 'reaction',
	'success', 'error', 'warning', 'info', 'blocked', 'retry',
	'start', 'stop', 'progress-step', 'complete', 'queued', 'checkpoint',
	'loading', 'processing', 'recording', 'connecting', 'scanning', 'streaming',
	'play', 'pause', 'seek', 'volume-change', 'skip-next', 'skip-previous',
	'connect', 'disconnect', 'lock', 'unlock', 'wake', 'sleep',
	'reward', 'level-up', 'achievement', 'streak', 'badge', 'bonus',
	'add-to-cart', 'remove-from-cart', 'checkout', 'purchase', 'coupon', 'refund'
] as const;
export type Sound = (typeof SOUNDS)[number];

export const isPack = (x: unknown): x is Pack => typeof x === 'string' && (PACKS as readonly string[]).includes(x);
export const isSound = (x: unknown): x is Sound => typeof x === 'string' && (SOUNDS as readonly string[]).includes(x);

/** Where the window serves one of a pack's sounds. */
export const soundUrl = (pack: Pack, sound: Sound): string => `/sounds/${pack}/${sound}.mp3`;
