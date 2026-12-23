<!-- The Image Viewer's toolbar (T), Blender's Image Editor's in View mode: Sample, then the
     Annotate tools (docs/editors/annotations.md#on-an-image). While one that draws is chosen, its
     settings are the active layer's, as Blender's annotate tool shows: its colour, the layer
     picked from a menu (or a new one), and its thickness. While a picture is marked for Segment,
     Point and Box come first (docs/ai/models/editing-images.md#segmenting). -->
<script lang="ts">

    import AnnotateTools from '#lib/app/annotate/AnnotateTools.svelte';
    import Button from '#lib/components/Button.svelte';
    import MenuButton from '#lib/components/MenuButton.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import { PEN_THICKNESS, PEN_THICKNESS_MAX, PEN_THICKNESS_MIN } from '#lib/app/annotate/strokes.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { LAYER_COLOUR, LAYER_NAME, type ImageAnnotations } from './image-annotations.svelte.ts';
    import { marking, type MarkTool } from './marking.svelte.ts';

    interface Props {
        notes:    ImageAnnotations;
        /** The picture is being marked for Segment. */
        marking?: boolean;
    }

    let { notes, marking: marks = false }: Props = $props();

    const mark_tools = (): { tool: MarkTool; icon: string; label: string; tooltip: string }[] => [
        { tool: 'point', icon: 'lucide:crosshair', label: t('Point'), tooltip: tip('Point: click to include what’s under it, Ctrl+click to leave it out') },
        { tool: 'box', icon: 'lucide:square-dashed', label: t('Box'), tooltip: tip('Box: drag a box round an object') }
    ];

    function pick(tool: MarkTool) {
        notes.annotating.stop();
        notes.annotating.tool = 'select';
        marking.tool = tool;
    }

    const active = $derived(notes.active);

    const layer_items = () => [
        ...[...notes.layers].reverse().map((l) => ({ id: `l:${l.name}`, label: l.name, swatch: l.colour, checked: l === active, onclick: () => notes.pick(l.name) })),
        { id: 'new', label: t('New Layer'), icon: 'lucide:plus', separator: notes.layers.length > 0, onclick: () => notes.addLayer() }
    ];

</script>

<!-- Its own box, which fills the toolbar, so the tools sit at its top as the Node Editor's do. -->
<div class="it">
    {#if marks}
        <div class="it-marks" role="toolbar" aria-label={t('Marks')}>
            {#each mark_tools() as tl (tl.tool)}
                <Button compact size="sm" variant={marking.tool === tl.tool ? 'solid' : 'ghost'} icon={tl.icon} aria_label={tl.label} tooltip={tl.tooltip} onclick={() => pick(tl.tool)} />
            {/each}
        </div>
    {/if}
    <AnnotateTools
        annotating={notes.annotating}
        column
        pen={{}}
        onpen={() => {}}
        disabled={!notes.key}
        elsewhere={marks && !!marking.tool}
        onpick={() => (marking.tool = null)}
        first={{ icon: 'lucide:pipette', label: t('Sample'), tooltip: tip('Sample: drag to read the pixel under the pointer') }}
    >
        {#snippet settings()}
            <div class="it-swatch" style:background={active?.colour ?? LAYER_COLOUR}></div>
            <MenuButton compact size="sm" label={active?.name ?? LAYER_NAME} aria_label={t('Layer')} tooltip={tip('The layer new strokes go on')} heading={t('Layer')} items={layer_items} />
            <div class="it-thickness">
                <NumberField
                    compact
                    integer
                    slider
                    label={t('Thickness')}
                    value={active?.thickness ?? PEN_THICKNESS}
                    min={PEN_THICKNESS_MIN}
                    max={PEN_THICKNESS_MAX}
                    disabled={!active}
                    onchange={(v) => active && notes.setLayer(active.name, { thickness: v }, t('Layer Thickness'), true)}
                />
            </div>
        {/snippet}
    </AnnotateTools>
</div>


<style>

    .it {
        display:        flex;
        flex-direction: column;
        padding:        var(--space-xs);
    }

    .it-marks {
        display:        flex;
        flex-direction: column;
        align-items:    flex-start;
        gap:            var(--space-3xs);
        padding-block-end: var(--space-xs);
        margin-block-end:  var(--space-xs);
        border-block-end:  var(--border-width-sm) solid var(--colour-border-default);
    }

    .it-swatch {
        inline-size:         0.75rem;
        block-size:          0.75rem;
        border-radius:       var(--radius-circle);
        margin-inline-start: var(--space-xs);
    }

    .it-thickness { inline-size: 8rem; }

</style>
