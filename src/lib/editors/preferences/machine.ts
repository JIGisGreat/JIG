/* The engine machine's state (docs/editors/preferences/models.md#machine), as Preferences › System
   › About's Machine panel shows it: read from `/api/system/state` every two seconds while the panel
   is in view and the page is shown, and not at all otherwise. */

import { engineCallOrThrow } from '#lib/app/engine.svelte.ts';

export interface Volume {
	/** What JIG keeps there: `data`, `files`, `cache`, `models`. */
	holds: string[];
	path: string;
	total: number;
	used: number;
	free: number;
}

export interface Gpu {
	name: string;
	vendor: string;
	total: number;
	used: number;
	free: number;
	/** Apple's chips: its memory is the system's. */
	unified?: boolean;
	/** Use (%), temperature and its limit (°C: where an NVIDIA card slows down, an AMD card's critical point), and driver, where they can be read. */
	use?: number | null;
	temperature?: number | null;
	temperature_limit?: number | null;
	driver?: string | null;
}

export interface MachineState {
	storage: Volume[];
	cpu: { use: number | null; cores: number | null; available: number | null; name: string; load: number[] | null };
	memory: { total: number; available: number; used: number } | null;
	gpus: Gpu[];
	/** Why there's no GPU: none found, or NVIDIA's tool here without its driver. */
	no_gpu: 'none' | 'unreadable' | null;
	/** llama.cpp's and PyTorch's build installed, null for none, and whether it runs on the GPU. */
	runtimes: { label: string; build: string | null; gpu: boolean }[];
}

/** How often it's read while shown, in milliseconds. */
export const EVERY = 2000;

/** Read the state into `got` (or the error into `failed`) while `el` is in view and the page is
    shown: at once as it comes into view, then every `EVERY`. Returns the stop function. */
export function followMachine(el: Element, got: (state: MachineState) => void, failed: (error: unknown) => void): () => void {
	let seen = false;
	let timer: ReturnType<typeof setInterval> | undefined;
	let reading = false;

	const read = async () => {
		if (reading) return;
		reading = true;
		try {
			got(await engineCallOrThrow<MachineState>('GET', '/api/system/state'));
		} catch (e) {
			failed(e);
		} finally {
			reading = false;
		}
	};
	const update = () => {
		const shows = seen && !document.hidden;
		if (shows && timer === undefined) {
			void read();
			timer = setInterval(read, EVERY);
		} else if (!shows && timer !== undefined) {
			clearInterval(timer);
			timer = undefined;
		}
	};
	// Not in view: another tab, scrolled away, the panel closed (its body isn't laid out).
	const watcher = new IntersectionObserver((entries) => {
		seen = entries[entries.length - 1].isIntersecting;
		update();
	});
	watcher.observe(el);
	document.addEventListener('visibilitychange', update);
	return () => {
		watcher.disconnect();
		document.removeEventListener('visibilitychange', update);
		seen = false;
		update();
	};
}
