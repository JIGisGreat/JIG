/* Saving the layout (docs/editors/window/saving-and-undo.md#saving): the debounced write, the
   revision it expects (docs/architecture/operations/how-it-works.md#whole-document-writes), and
   another tab's or an agent's save taken up before this tab's next one: this tab's change is made
   again over it (./rebase.ts) rather than either being lost. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { toast } from '#lib/state/toast.svelte.ts';
import { clientHeaders, mine, onDataChange } from '../engine.svelte.ts';
import { rebaseLayout } from './rebase.ts';

/** A layout as the engine had it, and its revision. */
interface Saved {
	data: unknown;
	revision: string;
}

/** The saved layout as the engine has it: `{}` when there's none. Asked a few times, as the
    engine may be restarting; throws if it never answers, so a layout the editor fell back to
    is never saved over the real one (B10). */
export async function fetchLayout(): Promise<Saved> {
	let error: unknown;
	for (let i = 0; i < 5; i++) {
		if (i) await new Promise((r) => setTimeout(r, i * 500));
		try {
			const res = await fetch('/api/layout');
			// Its revision, which a save sends back: one written since (another tab, an agent) is
			// refused, never replaced.
			if (res.ok) return { revision: res.headers.get('x-revision') ?? '', data: await res.json() };
			error = new Error(`the layout didn't load: engine responded ${res.status}`);
		} catch (e) {
			error = e;
		}
	}
	throw error;
}

/** What this tab's changes are made over: the layout as it last read or wrote it, as the window
    shows it, and its revision. Null before it's read. */
let base: Saved | null = null;
/** A layout another tab or an agent saved since `base`, heard of and read, not yet taken up. */
let newer: Saved | null = null;

let timer: ReturnType<typeof setTimeout> | undefined;
let waiting: string | null = null;
let last = '';
let held = false;

/** Stop saving the layout: the engine has just deleted it (Delete Everything), and the window
    is about to load again. */
export function holdLayout(): void {
	held = true;
	clearTimeout(timer);
	waiting = null;
}

/** Whether saving is stopped (`holdLayout`). */
export const holding = () => held;

/** How the window shows a layout, and the JSON of what it shows (../layout.svelte.ts). */
let window_: { show: (data: unknown) => Promise<void>; json: () => string } = { show: async () => undefined, json: () => '' };

/** The layout read and shown: changes are made over it from now on. */
export function shown(revision: string, how: typeof window_): void {
	window_ = how;
	base = { data: JSON.parse(how.json()), revision };
	newer = null;
}

/** Save `json` half a second from now unless it's what's saved already or changes again. */
export function saveSoon(json: string): void {
	// Back to what's saved: a save still waiting would write the change just undone.
	clearTimeout(timer);
	waiting = null;
	if (json === last) return;
	waiting = json;
	timer = setTimeout(() => putLayout(json), 500);
}

/** The save under way: the next one waits for it, to send the revision it gave. */
let sending: Promise<void> = Promise.resolve();

const inTurn = (job: () => Promise<void>) => (sending = sending.then(job, job));

// Another tab or an agent saved it: read it now, to take it up before this tab's next save.
onDataChange((c) => {
	if (c.what !== 'window' || mine(c) || held) return;
	inTurn(async () => {
		if (base && c.revision === base.revision) return;
		try {
			const got = await fetchLayout();
			if (got.revision !== base?.revision) newer = got;
		} catch {
			/* the engine is away: a save that's refused reads it then */
		}
	});
});

function putLayout(json: string, leaving = false): void {
	clearTimeout(timer);
	waiting = null;
	if (held) return;
	last = json;
	if (!leaving) return void inTurn(() => send(json));
	// Leaving the page there's no time to wait: it goes now, over a newer layout heard of, and
	// the request outlives the page as far as the browser lets one (64 KB). A save of this tab's
	// still in flight doesn't refuse it: the engine knows its own tab's writes.
	const body = newer ? JSON.stringify(over(json, newer)) : json;
	const keepalive = new TextEncoder().encode(body).length < 60_000;
	void put(body, (newer ?? base)?.revision ?? null, keepalive).catch(() => undefined);
}

/** `json`, a change made over `base`, made again over `to`. The workspace this tab shows stays
    the one it shows, while it's there: another tab's switch isn't this one's. */
function over(json: string, to: Saved): unknown {
	const ours = JSON.parse(json) as { active?: unknown };
	const made = rebaseLayout(base?.data ?? {}, ours, to.data) as { active?: unknown; workspaces?: { id?: unknown }[] };
	if (made && Array.isArray(made.workspaces) && made.workspaces.some((w) => w?.id === ours.active)) made.active = ours.active;
	return made;
}

function put(body: string, revision: string | null, keepalive = false): Promise<Response> {
	const query = revision === null ? '' : `?expect=${encodeURIComponent(revision)}`;
	return fetch(`/api/layout${query}`, { method: 'PUT', headers: { 'content-type': 'application/json', ...clientHeaders }, body, keepalive });
}

/** Send `json`, taking up a newer layout first. Refused (another's save came between), the
    newer one is read and the change made over it again, once; refused again, it's left. */
async function send(json: string): Promise<void> {
	if (held) return;
	for (let tries = 0; tries < 2; tries++) {
		try {
			let body = json;
			let expect = base?.revision ?? null;
			if (newer) {
				const to = newer;
				// Shown as it'll be saved, and saved as the window has it.
				await window_.show(over(json, to));
				body = last = window_.json();
				// What the window saves of it now is this: not again.
				if (waiting === last) {
					clearTimeout(timer);
					waiting = null;
				}
				expect = to.revision;
				newer = null;
				base = { data: JSON.parse(body), revision: to.revision };
			}
			const res = await put(body, expect);
			if (res.ok) {
				const revision = ((await res.json()) as { revision?: string }).revision;
				base = { data: JSON.parse(body), revision: revision ?? base?.revision ?? '' };
				return;
			}
			if (res.status !== 409) return void (last = '');
			if (held) return;
			newer = await fetchLayout();
		} catch {
			return void (last = '');
		}
	}
	// Changed elsewhere twice running: what's saved is shown, and said so.
	try {
		if (newer) {
			await window_.show(newer.data);
			shown(newer.revision, window_);
		}
	} finally {
		last = '';
		toast.warning(t('The window kept being changed elsewhere (another tab or an agent), so it was reloaded. Your last change wasn’t saved.'), 8000);
	}
}

/** Call from an effect: a save still waiting is sent at once as the page is left or hidden, so
    a change made in its last half second isn't lost. */
export function saveOnLeaving(): () => void {
	const now = () => waiting !== null && putLayout(waiting, true);
	const hidden = () => document.visibilityState === 'hidden' && now();
	window.addEventListener('pagehide', now);
	document.addEventListener('visibilitychange', hidden);
	return () => {
		window.removeEventListener('pagehide', now);
		document.removeEventListener('visibilitychange', hidden);
	};
}
