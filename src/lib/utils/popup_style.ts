/**
 * Compute position styles for portalled popup panels.
 *
 * `popup_anchored` — positions a panel relative to a trigger with configurable
 * side (top/right/bottom/left) and alignment ('start', 'center' or 'end'). Used by
 * Dropdown and Popover.
 *
 * `popup_below` — positions a panel below or above a trigger (flipping when
 * there is insufficient space below), aligned to the trigger's left edge, and
 * optionally sized to match the trigger width. Used by the pickers, whose
 * panels are `PickerPanel`s.
 *
 * `keep_in_view` — an action for such a panel: once it's drawn and has a width,
 * moves it left as far as it runs past the window's right edge.
 *
 * Under a language written right to left (`page_rtl`) they mirror, as the page
 * does (docs/architecture/i18n/language.md#right-to-left): 'start' is the trigger's right
 * edge, `popup_below` aligns to it, and `keep_in_view` keeps the left edge in.
 * A side ('left', 'right') is where the caller put it.
 */

/** Whether the page is written right to left. */
export const page_rtl = (): boolean =>
    typeof document !== 'undefined' && document.documentElement.dir === 'rtl';

/** Where a line starts on a box: its left, or its right under right to left. A `PopupMenu`
    opened from a button is given this as its `x`, and opens from there toward the line's end. */
export const line_start = (r: DOMRect): number => (page_rtl() ? r.right : r.left);

export type Side  = 'top' | 'right' | 'bottom' | 'left';
export type Align = 'start' | 'center' | 'end';

export function popup_anchored(
    r:      DOMRect,
    side:   Side  = 'bottom',
    align:  Align = 'start',
    offset: number = 4,
): string {
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const parts: string[] = [];

    if      (side === 'bottom') parts.push(`top:${r.bottom + offset}px`);
    else if (side === 'top')    parts.push(`bottom:${vh - r.top + offset}px`);
    else if (side === 'right')  parts.push(`left:${r.right + offset}px`);
    else                        parts.push(`right:${vw - r.left + offset}px`);

    if (side === 'bottom' || side === 'top') {
        const edge = align === 'center' ? align : (align === 'start') !== page_rtl() ? 'left' : 'right';
        if      (edge === 'left')    parts.push(`left:${r.left}px`);
        else if (edge === 'right')   parts.push(`right:${vw - r.right}px`);
        else parts.push(`left:${r.left + r.width / 2}px;transform:translateX(-50%)`);
    } else {
        if      (align === 'start')  parts.push(`top:${r.top}px`);
        else if (align === 'end')    parts.push(`bottom:${vh - r.bottom}px`);
        else parts.push(`top:${r.top + r.height / 2}px;transform:translateY(-50%)`);
    }

    return parts.join(';');
}

export function popup_below(
    r:         DOMRect,
    offset:    number  = 4,
    min_below: number  = 240,
    width?:    boolean,
): string {
    const vh    = window.innerHeight;
    const below = vh - r.bottom;
    const above = r.top;
    const vert  = (below >= min_below || below >= above)
        ? `top:${r.bottom + offset}px`
        : `bottom:${vh - r.top + offset}px`;
    const w = width ? `;width:${r.width}px` : '';
    const edge = page_rtl() ? `right:${window.innerWidth - r.right}px` : `left:${r.left}px`;
    return `${vert};${edge}${w}`;
}

export function keep_in_view(el: HTMLElement, pad = 4) {
    const r  = el.getBoundingClientRect();
    const vw = window.innerWidth;
    // As little as it must, back inside each edge; the line's start edge wins when it's wider
    // than the window. Moved by the edge it's placed by, so a centred one stays centred on it.
    const in_right = (s: number) => (r.right + s > vw - pad ? vw - pad - r.right : s);
    const in_left  = (s: number) => (r.left + s < pad ? pad - r.left : s);
    const shift = page_rtl() ? in_right(in_left(0)) : in_left(in_right(0));
    if (!shift) return;
    if (el.style.left)       el.style.left  = `${parseFloat(el.style.left) + shift}px`;
    else if (el.style.right) el.style.right = `${parseFloat(el.style.right) - shift}px`;
}
