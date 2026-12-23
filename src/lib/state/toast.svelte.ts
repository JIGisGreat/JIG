import { repeatOf } from './toast-repeat.ts';

export type ToastType = 'success' | 'error' | 'info' | 'warning';

/** A button on a toast, such as Review. */
export interface ToastAction {
    label:   string;
    onclick: () => void;
}

export interface ToastItem {
    id:      string;
    type:    ToastType;
    message: string;
    /** Its buttons, such as Review, or Open and Show in File Browser. */
    actions?: ToastAction[];
    /** One of the tray's notifications (docs/editors/window/tray.md): shown under the tray
        while it's there, at the bottom with System Notifications' while it isn't. */
    tray?:   boolean;
    /** How many times it's been said while shown: a repeat folds into it. */
    count?:  number;
}

/** A toast as it's remembered after it's gone: the window's Notifications lists them. */
export interface ToastRecord extends ToastItem {
    /** When it was shown, in milliseconds since the epoch. */
    time: number;
}

const HISTORY = 50;
const STORE   = 'jig.toasts';

export const toasts = $state<ToastItem[]>([]);

/** The toasts shown lately, oldest first. Kept for the tab's session (its actions aren't). */
export const toastHistory = $state<ToastRecord[]>(restore());

/** `quiet` while something lists toasts as they come (the System Notifications pop-up): they're
    only remembered, not shown; `tray_quiet` the same for the tray's, while its pop-up is open.
    `tray` while the tray is shown, whose toasts System Notifications doesn't list. While `calm`
    (Do Not Disturb) only errors and warnings show; the rest are only remembered. */
export const toastView = $state({ quiet: false, tray: false, tray_quiet: false, calm: false });

function restore(): ToastRecord[] {
    try {
        const saved = JSON.parse(sessionStorage.getItem(STORE) ?? '[]');
        return Array.isArray(saved) ? saved.slice(-HISTORY) : [];
    } catch {
        return [];
    }
}

function remember(item: ToastItem) {
    toastHistory.push({ ...item, time: Date.now() });
    if (toastHistory.length > HISTORY) toastHistory.splice(0, toastHistory.length - HISTORY);
    try {
        sessionStorage.setItem(STORE, JSON.stringify(toastHistory.map(({ actions: _, ...r }) => r)));
    } catch {
        /* storage is off: the history lasts until the tab reloads */
    }
}

export function clearToastHistory() {
    toastHistory.length = 0;
    try {
        sessionStorage.removeItem(STORE);
    } catch {
        /* nothing kept */
    }
}

/** Each shown toast's timer, so a repeat starts it again. */
const timers = new Map<string, ReturnType<typeof setTimeout>>();

function dismissIn(id: string, duration: number) {
    clearTimeout(timers.get(id));
    if (duration > 0) timers.set(id, setTimeout(() => dismiss(id), duration));
}

export function dismiss(id: string) {
    clearTimeout(timers.get(id));
    timers.delete(id);
    const i = toasts.findIndex(t => t.id === id);
    if (i !== -1) toasts.splice(i, 1);
}

/** A button for a toast, or several side by side. */
export type ToastActions = ToastAction | ToastAction[];

function push(message: string, type: ToastType, duration: number, action?: ToastActions, tray = false): string {
    const id = `t${Math.random().toString(36).slice(2, 9)}`;
    const actions = action ? [action].flat() : [];
    const item: ToastItem = { id, type, message, ...(actions.length ? { actions } : {}), ...(tray ? { tray } : {}) };
    const shown_in_tray = tray && toastView.tray;
    if (!shown_in_tray) remember(item);
    if (shown_in_tray ? toastView.tray_quiet : toastView.quiet) return id;
    if (toastView.calm && type !== 'error' && type !== 'warning') return id;
    // Said again while it's shown: counted on the one shown, its time started again.
    const again = repeatOf(toasts, item);
    if (again) {
        again.count = (again.count ?? 1) + 1;
        if (actions.length) again.actions = actions;
        dismissIn(again.id, duration);
        return again.id;
    }
    toasts.push(item);
    dismissIn(id, duration);
    return id;
}

/** `tray`: one of the tray's notifications, shown under it. */
export const toast = {
    success: (message: string, duration = 5000, action?: ToastActions, tray = false) => push(message, 'success', duration, action, tray),
    error:   (message: string, duration = 5000, action?: ToastActions, tray = false) => push(message, 'error',   duration, action, tray),
    info:    (message: string, duration = 5000, action?: ToastActions, tray = false) => push(message, 'info',    duration, action, tray),
    warning: (message: string, duration = 5000, action?: ToastActions, tray = false) => push(message, 'warning', duration, action, tray),
};
