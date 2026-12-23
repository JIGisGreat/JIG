/* A toast that says what one still shown says: folded into it, as Recent folds repeats
   (`utils/fold_repeats.ts`), rather than piled on top. Plain data, tested beside it. */

/** What a toast is, for telling repeats apart. */
export interface ToastLike {
	id: string;
	type: string;
	message: string;
	tray?: boolean;
	actions?: { label: string }[];
}

/** The toast shown that `item` repeats: the same kind, words, place and buttons. */
export function repeatOf<T extends ToastLike>(shown: readonly T[], item: ToastLike): T | undefined {
	const labels = (t: ToastLike) => (t.actions ?? []).map((a) => a.label).join('\u0000');
	return shown.find((t) => t.type === item.type && t.message === item.message && !!t.tray === !!item.tray && labels(t) === labels(item));
}
