/* A published page's background effects (docs/library/sites/publishing.md#background-effects): each
   canvas effect the publish page drew, marked `data-jig-effect` with its settings, drawn again here
   by the same code the window draws it with. Still while the reader's system asks for less motion
   (`prefers-reduced-motion`), drawn once, and stopped while it's out of sight. Built into
   `engine/jig/sites/effects.js` by `npm run site-effects` (scripts/site-effects.mjs), which a site
   links from the pages that have one. The effects drawn in CSS need no script. */

import { code } from './code.ts';
import { grain } from './grain.ts';
import type { Host, Running, Scale } from './host.ts';
import { particles } from './particles.ts';
import { rain } from './rain.ts';
import { snow } from './snow.ts';

type Settings = Record<string, unknown>;

/** Each effect drawn on a canvas, given its settings as the effect's own module takes them. */
const CANVAS: Record<string, (host: Host<never>) => Running | null> = { rain, particles, code, snow, grain };

const reduce = matchMedia('(prefers-reduced-motion: reduce)');

/** The screen's pixels to a CSS pixel, and the page's root font size over 16. */
const scale = (): Scale => ({ dpr: devicePixelRatio || 1, k: parseFloat(getComputedStyle(document.documentElement).fontSize) / 16 || 1 });

function start(box: Element): void {
	const make = CANVAS[box.getAttribute('data-jig-effect') ?? ''];
	const el = box.querySelector('canvas');
	if (!make || !el) return;
	let settings: Settings = {};
	try {
		settings = JSON.parse(box.getAttribute('data-jig-settings') ?? '{}') as Settings;
	} catch {
		return;
	}
	// Falling Code's icons, as the publish page gave them, in `currentColor`.
	let icons: Record<string, string> = {};
	try {
		icons = JSON.parse(box.getAttribute('data-jig-icons') ?? '{}') as Record<string, string>;
	} catch {
		icons = {};
	}
	let seen = true;
	const run = make({
		el,
		settings: () => settings as never,
		calm: () => !seen || document.hidden || reduce.matches,
		still: () => reduce.matches,
		at: scale(),
		icon: (name, ink) => icons[name]?.split('currentColor').join(ink) ?? null
	});
	if (!run) return;
	new IntersectionObserver((entries) => {
		seen = entries[entries.length - 1].isIntersecting;
		run.woken();
	}).observe(box);
	document.addEventListener('visibilitychange', () => run.woken());
	reduce.addEventListener('change', () => run.woken());
	addEventListener('resize', () => run.rescaled(scale()));
}

document.querySelectorAll('[data-jig-effect]').forEach(start);
