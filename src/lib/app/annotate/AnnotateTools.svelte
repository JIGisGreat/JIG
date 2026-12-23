<!-- Blender's annotate tools (docs/editors/annotations.md): Select, Annotate, Annotate Line,
     Annotate Polygon and Annotate Eraser, and while one of them is chosen its settings, the pen's
     colour and thickness, as Blender's tool settings. The eraser's ring follows the pointer while
     it erases. At the top of a toolbar, the Node Editor's and a canvas's, the pen wrapping to
     rows of its own under the tools; `disabled` leaves only Select, where nothing can be changed.
     An editor whose first tool isn't Select names its own (the Image Viewer's Sample), and one
     whose pen is its layer's gives what's shown in its place (`settings`). A toolbar that's a
     `column` (the Image Viewer's) stacks the tools down its edge, the pen under them. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import MenuButton from '#lib/components/MenuButton.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import type { Snippet } from 'svelte';
    import type { Annotating, AnnotateTool } from './annotating.svelte.ts';
    import { PEN_COLOURS, PEN_THICKNESS, PEN_THICKNESS_MAX, PEN_THICKNESS_MIN, penColour, type Pen } from './strokes.ts';
    import { paletteName } from '../appearance.svelte.ts';
    import { portal } from '#lib/utils/portal.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        annotating: Annotating;
        pen:        Pen;
        onpen:      (pen: Pen) => void;
        disabled?:  boolean;
        /** The first tool, in place of Select. */
        first?:     { icon: string; label: string; tooltip: string };
        /** In place of the pen's colour and thickness while a drawing tool is chosen. */
        settings?:  Snippet;
        /** A tool of the editor's own is chosen (the Image Viewer's Point), so none of these
            shows chosen; `onpick` is told when one is. */
        elsewhere?: boolean;
        onpick?:    () => void;
        /** The tools in a column, not a row that wraps. */
        column?:    boolean;
    }

    let { annotating, pen, onpen, disabled = false, first, settings, elsewhere = false, onpick, column = false }: Props = $props();

    const tools = (): { tool: AnnotateTool; icon: string; label: string; tooltip: string }[] => [
        { tool: 'select', ...(first ?? { icon: 'lucide:mouse-pointer-2', label: t('Select'), tooltip: tip('Select: a drag on empty space selects what it touches') }) },
        { tool: 'draw', icon: 'lucide:pencil', label: t('Annotate'), tooltip: tip('Annotate: draw freehand (D and drag)') },
        { tool: 'line', icon: 'lucide:slash', label: t('Annotate Line'), tooltip: tip('Annotate Line: a straight line (Alt+D and drag)') },
        { tool: 'poly', icon: 'lucide:spline', label: t('Annotate Polygon'), tooltip: tip('Annotate Polygon: a click at each point, then Enter (Shift+Alt+D and click)') },
        { tool: 'erase', icon: 'lucide:eraser', label: t('Annotate Eraser'), tooltip: tip('Annotate Eraser: drag over strokes to erase them (D and right-drag)') }
    ];

    const colour = $derived(pen.colour ?? PEN_COLOURS[0]);

    const colours = () => PEN_COLOURS.map((c) => ({
        id: c, label: paletteName(c), swatch: penColour(c), checked: c === colour,
        onclick: () => onpen({ ...pen, colour: c === PEN_COLOURS[0] ? undefined : c })
    }));

</script>

<div class="at" class:is-column={column} role="toolbar" aria-label={t('Annotate')}>
    {#each tools() as tl (tl.tool)}
        <Button
            compact
            variant={annotating.tool === tl.tool && !elsewhere ? 'solid' : 'ghost'}
            size="sm"
            icon={tl.icon}
            aria_label={tl.label}
            tooltip={tl.tooltip}
            disabled={disabled && tl.tool !== 'select'}
            onclick={() => { annotating.stop(); annotating.tool = tl.tool; onpick?.(); }}
        />
    {/each}
    {#if annotating.tool !== 'select' && annotating.tool !== 'erase' && !disabled && settings}
        <div class="at-sep"></div>
        {@render settings()}
    {:else if annotating.tool !== 'select' && annotating.tool !== 'erase' && !disabled}
        <div class="at-sep"></div>
        <div class="at-swatch" style:background={penColour(colour)}></div>
        <MenuButton compact size="sm" label={paletteName(colour)} aria_label={t('Colour')} tooltip={tip('The colour new strokes are drawn in')} items={colours} />
        <div class="at-thickness">
            <NumberField
                compact
                integer
                label={t('Thickness')}
                value={pen.thickness ?? PEN_THICKNESS}
                min={PEN_THICKNESS_MIN}
                max={PEN_THICKNESS_MAX}
                slider
                onchange={(v) => onpen({ ...pen, thickness: v === PEN_THICKNESS ? undefined : v })}
            />
        </div>
    {/if}
</div>

{#if annotating.eraser}
    {@const e = annotating.eraser}
    <div class="at-eraser" use:portal style:translate="{e.x - e.r}px {e.y - e.r}px" style:width="{2 * e.r}px" style:height="{2 * e.r}px"></div>
{/if}

<style>

    .at {
        display:     flex;
        flex-wrap:   wrap;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .at.is-column {
        flex-direction: column;
        align-items:    flex-start;
    }

    /* The pen wraps to rows of its own under the tools. */
    .at-sep { flex-basis: 100%; }

    .at-swatch {
        inline-size:   0.75rem;
        block-size:    0.75rem;
        border-radius: var(--radius-circle);
        margin-inline-start: var(--space-xs);
    }

    .at-thickness { inline-size: 8rem; }

    .at-eraser {
        position:       fixed;
        top:            0;
        left:           0; /* physical: placed from the pointer's clientX, in any language */
        box-sizing:     border-box;
        border:         1px solid var(--colour-text-primary);
        border-radius:  var(--radius-circle);
        pointer-events: none;
        z-index:        var(--z-tooltip);
    }

</style>
