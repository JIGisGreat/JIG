/* The window's System Notifications pop-up
   (docs/editors/window/status-bar.md#system-notifications), opened from the middle of the status
   bar: questions waiting for the user, the run in progress and the queue, and the toasts shown
   lately. While it's open, new toasts are listed there instead of popping up over it. View state
   only: nothing here is saved or sent to the engine.

   And desktop notifications, the system's own through the browser's Notification API, once
   Preferences › Interface › Notifications turns them on: shown only while JIG isn't the window in
   front, and under Do Not Disturb only for what's `urgent` (an agent's question). */

import { toast, toastHistory, toastView } from '#lib/state/toast.svelte.ts';
import { interfacePrefs } from './interface.svelte.ts';
import { rpt } from '#lib/i18n/i18n.svelte.ts';

export const notifications = $state({
	open: false,
	/** When the pop-up was last closed: toasts after that are unseen. */
	seen: Date.now()
});

export function openNotifications(): void {
	notifications.open = true;
	toastView.quiet = true;
}

export function closeNotifications(): void {
	notifications.open = false;
	notifications.seen = Date.now();
	toastView.quiet = false;
}

export function toggleNotifications(): void {
	if (notifications.open) closeNotifications();
	else openNotifications();
}

/** Toasts shown since the pop-up was last closed. */
export function unseenCount(): number {
	if (notifications.open) return 0;
	let n = 0;
	for (let i = toastHistory.length - 1; i >= 0 && toastHistory[i].time > notifications.seen; i--) n++;
	return n;
}

const supported = () => typeof Notification !== 'undefined';

/** A desktop notification, if they're on and allowed, JIG isn't in front, and Do Not Disturb
    isn't on or it's `urgent`. Clicking it brings the window forward and does `onclick`. */
export function systemNotify(title: string, body: string, onclick?: () => void, urgent = false): void {
	if (!interfacePrefs.system_notifications || !supported() || Notification.permission !== 'granted') return;
	if (interfacePrefs.do_not_disturb && !urgent) return;
	if (!document.hidden && document.hasFocus()) return;
	try {
		const n = new Notification(title, { body, icon: '/favicon.svg' });
		n.onclick = () => {
			window.focus();
			onclick?.();
			n.close();
		};
	} catch {
		/* the browser shows them only from a service worker (Chrome on Android) */
	}
}

/** Turn desktop notifications on or off; on asks the browser's permission first, and stays off if
    it isn't given. */
export async function setSystemNotifications(on: boolean): Promise<void> {
	if (!on) {
		interfacePrefs.system_notifications = false;
		return;
	}
	if (!supported()) {
		toast.warning(rpt('This browser has no desktop notifications'));
		return;
	}
	const allowed = Notification.permission === 'granted' || (await Notification.requestPermission()) === 'granted';
	interfacePrefs.system_notifications = allowed;
	if (!allowed) toast.warning(rpt('The browser didn\'t allow notifications: allow them in its site settings, then turn this on again'), 10000);
}
