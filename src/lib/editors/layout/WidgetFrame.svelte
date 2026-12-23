<!-- The Layout Editor's canvas for a widget (docs/editors/layout-editor/the-editor.md): the
     widget live at the size it's placed at, in cells of a dashboard's usual grid, as tall as its
     content with Height Fit, and with a fixed number of rows a dashed line where that height ends
     and what's below it, which scrolls on a dashboard, dimmed. On its card, as a dashboard draws
     it, unless its Background is None: then only a dashed outline, so what's behind shows. In Edit mode a click on the space
     around it selects nothing. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import WidgetView from './WidgetView.svelte';
    import type { LayoutInfo, WidgetInstance } from './layouts.svelte.ts';

    interface Props {
        w:        LayoutInfo;
        inst:     WidgetInstance;
        edit:     boolean;
        marked:   ReadonlySet<string>;
        onselect: (id: string | null, e: MouseEvent) => void;
        onmenu:   (e: MouseEvent, id: string) => void;
    }

    let { w, inst, edit, marked, onselect, onmenu }: Props = $props();

    const CELL = { w: 88, h: 64, gap: 8 };
    const cells = (n: number, size: number) => n * (size + CELL.gap) - CELL.gap;
    const frame = $derived({ w: cells(w.w, CELL.w), h: w.fit ? CELL.h : cells(w.h, CELL.h) });
    let drawn = $state(0);
    const cut = $derived(!w.fit && drawn > frame.h + 1);
    const size_note = $derived(
        w.fit ? t('{columns} × the rows it needs on a dashboard', { columns: t(['{n} column', '{n} columns'], { n: w.w }) })
        : t('{columns} × {rows} on a dashboard', { columns: t(['{n} column', '{n} columns'], { n: w.w }), rows: t(['{n} row', '{n} rows'], { n: w.h }) })
    );

</script>

<!-- svelte-ignore a11y_click_events_have_key_events -->
<div class="we-scroll nowheel" role="presentation" onclick={(e) => edit && onselect(null, e)}>
    <div class="we-frame" class:is-bare={inst.surface('background') === 'none'} style="width: {frame.w}px; min-height: {frame.h}px;" bind:clientHeight={drawn}>
        <WidgetView {inst} {edit} {marked} {onselect} {onmenu} />
        {#if cut}
            <div class="we-cut" style="top: {frame.h}px;" aria-hidden="true">
                <div class="we-cut-label">{t(['Cut off at {n} row: scrolls on a dashboard', 'Cut off at {n} rows: scrolls on a dashboard'], { n: w.h })}</div>
            </div>
        {/if}
    </div>
    <div class="we-size">{edit ? t('{size} · Edit mode: click to select', { size: size_note }) : size_note}</div>
</div>

<style>

    .we-scroll {
        position:       absolute;
        inset:          0;
        overflow:       auto;
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-xs);
        padding:        var(--space-lg) var(--space-sm);
    }

    /* The widget pads itself, on its own background. */
    .we-frame {
        position:       relative;
        flex:           none;
        display:        flex;
        flex-direction: column;
        max-width:      100%;
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-lg);
        background:     color-mix(in srgb, var(--colour-bg-surface) 82%, transparent);
        box-shadow:     var(--shadow-md);
    }

    .we-frame.is-bare {
        border-style: dashed;
        background:   none;
        box-shadow:   none;
    }

    /* What a fixed height cuts off: below the line, dimmed. */
    .we-cut {
        position:       absolute;
        inset-inline:   0;
        bottom:         0;
        border-top:     var(--border-width-md) dashed var(--colour-feedback-warning);
        background:     color-mix(in srgb, var(--colour-bg-base) 55%, transparent);
        pointer-events: none;
    }

    .we-cut-label {
        position:         absolute;
        top:              0;
        inset-inline-end: var(--space-xs);
        translate:        0 -50%;
        padding:          0 var(--space-2xs);
        border-radius:    var(--radius-sm);
        background:       var(--colour-feedback-warning-subtle);
        color:            var(--colour-feedback-warning);
        font-size:        var(--font-size-2xs);
    }

    .we-size {
        color:     var(--colour-text-tertiary);
        font-size: var(--font-size-xs);
    }

</style>
