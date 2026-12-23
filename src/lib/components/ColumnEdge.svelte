<!-- A column heading's draggable edge, as a spreadsheet's: drag it to set the column's width,
     double-click it to fit the column to what it holds. It sits on its heading's right edge, or
     its left (`side`) where the column grows leftward, as ListView's columns do after the name,
     which takes what's left. Its heading must be positioned. Table's and ListView's headings. -->
<script lang="ts">

    import { tip } from '#lib/i18n/i18n.svelte.ts';
    import { drawnScale } from '#lib/utils/drawn_scale.ts';

    interface Props {
        side?:    'left' | 'right';
        /** The column's width in pixels as it's dragged. */
        onmove:   (width: number) => void;
        /** The width when the drag ends. */
        onend:    (width: number) => void;
        onfit:    () => void;
    }

    let {
        side = 'right',
        onmove,
        onend,
        onfit,
    }: Props = $props();

    const MIN_WIDTH = 40;

    let dragging = $state(false);

    function pointerdown(e: PointerEvent) {
        if (e.button !== 0) return;
        // No text selected as it's dragged; captured, the pointer keeps the edge's cursor anywhere,
        // and nothing outside the edge restyles (a class on the body restyled every row).
        e.preventDefault();
        e.stopPropagation();
        const handle = e.currentTarget as HTMLElement;
        // Laid out, and moved by in those terms, as a canvas window draws it scaled.
        const from = handle.parentElement!.offsetWidth;
        const s = drawnScale(handle.parentElement);
        const x = e.clientX;
        const sign = side === 'left' ? -1 : 1;
        let width = Math.round(from);
        handle.setPointerCapture(e.pointerId);
        dragging = true;
        onmove(width);
        const move = (m: PointerEvent) => {
            width = Math.max(MIN_WIDTH, Math.round(from + (sign * (m.clientX - x)) / s));
            onmove(width);
        };
        const end = () => {
            handle.removeEventListener('pointermove', move);
            handle.removeEventListener('pointerup', end);
            handle.removeEventListener('pointercancel', end);
            dragging = false;
            onend(width);
        };
        handle.addEventListener('pointermove', move);
        handle.addEventListener('pointerup', end);
        handle.addEventListener('pointercancel', end);
    }

</script>

<!-- svelte-ignore a11y_no_static_element_interactions -->
<div
    class="ce"
    class:is-left={side === 'left'}
    class:is-dragging={dragging}
    data-column-edge
    data-tooltip={tip('Drag to resize, double-click to fit')}
    onpointerdown={pointerdown}
    ondblclick={(e) => { e.stopPropagation(); onfit(); }}
></div>

<style>

    .ce {
        position: absolute;
        top:      0;
        inset-inline-end:    0;
        bottom:   0;
        z-index:  var(--z-raised);
        width:    var(--space-xs);
        cursor:   col-resize;
    }

    /* A left edge sits in the gap before its heading (`--column-edge-gap`, the row's). */
    .ce.is-left {
        inset-inline-end: auto;
        inset-inline-start:  calc(-0.5 * var(--column-edge-gap, 0px));
        translate: -50% 0;
    }

    .ce::after {
        content:    '';
        position:   absolute;
        inset:      25% calc(50% - 0.5px);
        background: var(--colour-border-default);
    }

    .ce:hover::after,
    .ce.is-dragging::after { inset-block: 0; background: var(--colour-primary); }

</style>
