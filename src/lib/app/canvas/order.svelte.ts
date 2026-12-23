/* Order on a canvas (docs/editors/window/canvas-items.md#order-on-a-canvas): what's used comes to
   the front of the one stack its windows, notes, texts and pictures share (./stack.ts), and Order's
   four move what's selected, each an undo step, as Miro's are (4ab0). */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import type { Canvas, Workspace } from '../layout.svelte.ts';
import { planeStep } from './plane-step.svelte.ts';
import { reorder, stackOf, type Order } from './stack.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';

/** Bring one to the front, when it's used or made. Not a step: where a window is isn't one. */
export function toFront(canvas: Canvas, id: string): void {
	const stack = stackOf(canvas);
	if (stack.at(-1) === id && canvas.order) return;
	canvas.order = [...stack.filter((x) => x !== id), id];
}

/** Move what's selected in the stack, as one undo step. */
export function setOrder(ws: Workspace, ids: string[], how: Order): void {
	const canvas = ws.canvas;
	if (!canvas || !ids.length) return;
	const before = stackOf(canvas);
	canvas.order = reorder(before, ids, how);
	planeStep(ws, 'order', ORDER_NAMES[how](), before);
}

const ORDER_NAMES: Record<Order, () => string> = {
	front: () => t('Bring to Front'),
	forward: () => t('Bring Forward'),
	backward: () => t('Send Backward'),
	back: () => t('Send to Back')
};

/** The right-click's Order, for every window, note, text and picture selected. */
export function orderItem(ws: Workspace, ids: string[]): MenuButtonItem {
	const item = (how: Order, icon: string, keys: string): MenuButtonItem => ({ id: how, label: ORDER_NAMES[how](), icon, keys, onclick: () => setOrder(ws, ids, how) });
	return {
		id: 'order', label: t('Order'), icon: 'lucide:layers',
		children: [
			item('front', 'lucide:bring-to-front', t('Ctrl+Shift+]', null, 'key')),
			item('forward', 'lucide:arrow-up', t('Ctrl+]', null, 'key')),
			item('backward', 'lucide:arrow-down', t('Ctrl+[', null, 'key')),
			item('back', 'lucide:send-to-back', t('Ctrl+Shift+[', null, 'key'))
		]
	};
}

/** Order's keys over the plane, as Figma's: Ctrl+] and Ctrl+[ a place, with Shift to
    the front or back. */
export function orderKey(e: KeyboardEvent): Order | null {
	if (!(e.ctrlKey || e.metaKey) || e.altKey) return null;
	if (e.code === 'BracketRight') return e.shiftKey ? 'front' : 'forward';
	if (e.code === 'BracketLeft') return e.shiftKey ? 'back' : 'backward';
	return null;
}
