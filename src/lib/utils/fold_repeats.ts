/* Repeats folded into one row, as browser consoles fold them: Info's log
   (docs/editors/info.md#repeats) and Notifications' Recent
   (docs/editors/window/status-bar.md#system-notifications). */

/** A run of items that say the same: the latest, each one's time in order, and the first's key,
    so a row keeps its place and its opening as repeats come. */
export type Folded<T> = { key: string; item: T; times: number[] };

/** Items one after another that `same` matches folded into one row each, oldest first. */
export function foldRepeats<T>(
    items: readonly T[],
    same: (a: T, b: T) => boolean,
    key: (item: T) => string,
    time: (item: T) => number,
): Folded<T>[] {
    const out: Folded<T>[] = [];
    for (const it of items) {
        const last = out.at(-1);
        if (last && same(last.item, it)) {
            last.item = it;
            last.times.push(time(it));
        } else out.push({ key: key(it), item: it, times: [time(it)] });
    }
    return out;
}
