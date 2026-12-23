<!-- The Image Viewer's annotation layers (docs/editors/annotations.md#on-an-image), Blender's
     Annotations panel: a row a layer, top first, with its colour, its name (double-click to rename)
     and its eye; + adds one, − removes the active one, and the arrows move it; under them the
     active layer's Opacity and Thickness. Each change is an undo step, a slider's once it settles
     (`ImageAnnotations`). -->
<script lang="ts">

    import { tick } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import ColourPicker from '#lib/components/ColourPicker.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { PEN_THICKNESS_MAX, PEN_THICKNESS_MIN } from '#lib/app/annotate/strokes.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import type { ImageAnnotations, Layer } from './image-annotations.svelte.ts';

    interface Props {
        notes: ImageAnnotations;
    }

    let { notes }: Props = $props();

    const active = $derived(notes.active);
    /** Top first, as Blender lists them. */
    const rows = $derived([...notes.layers].reverse());
    const at = $derived(active ? notes.layers.indexOf(active) : -1);

    let renaming = $state<string | null>(null);
    let panel = $state<HTMLDivElement>();

    async function rename(layer: Layer) {
        renaming = layer.name;
        await tick();
        const input = panel?.querySelector<HTMLInputElement>('.al-rename input');
        input?.focus();
        input?.select();
    }

    function finish(e: Event) {
        const was = renaming;
        renaming = null;
        const name = (e.currentTarget as HTMLInputElement).value;
        if (was && name !== was) notes.setLayer(was, { name }, t('Rename Annotation Layer'));
    }

    function rename_keys(e: KeyboardEvent) {
        e.stopPropagation();
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
        if (e.key === 'Escape') renaming = null;
    }

</script>

<div class="al" bind:this={panel}>
    <div class="al-head">
        <div class="al-title">{t('Annotations')}</div>
        <Button size="xs" compact variant="ghost" icon="lucide:plus" tooltip={tip('Add an annotation layer')} disabled={!notes.key} onclick={() => notes.addLayer()} />
        <Button size="xs" compact variant="ghost" icon="lucide:minus" tooltip={tip('Remove the active layer and its strokes')} disabled={!active} onclick={() => notes.removeLayer()} />
        <Button size="xs" compact variant="ghost" icon="lucide:chevron-up" tooltip={tip('Move the active layer up')} disabled={!active || at >= notes.layers.length - 1} onclick={() => notes.moveLayer(1)} />
        <Button size="xs" compact variant="ghost" icon="lucide:chevron-down" tooltip={tip('Move the active layer down')} disabled={at <= 0} onclick={() => notes.moveLayer(-1)} />
    </div>

    {#if !rows.length}
        <div class="esb-empty">{t('No annotations. Draw with the Annotate tool, or hold D and drag.')}</div>
    {:else}
        <div class="al-list" role="listbox" aria-label={t('Annotation layers')}>
            {#each rows as layer (layer.name)}
                <div
                    class="al-row"
                    class:is-active={layer === active}
                    role="option"
                    tabindex="-1"
                    aria-selected={layer === active}
                    aria-label={layer.name}
                    onclick={() => notes.pick(layer.name)}
                    ondblclick={() => rename(layer)}
                    onkeydown={(e) => e.key === 'F2' && rename(layer)}
                >
                    <ColourPicker compact value={layer.colour} onchange={(c) => notes.setLayer(layer.name, { colour: c.slice(0, 7).toUpperCase() }, t('Layer Colour'), true)}>
                        {#snippet trigger()}
                            <span class="al-swatch" style:background={layer.colour} aria-label={t('Colour')} data-tooltip={tip('The layer’s colour')}></span>
                        {/snippet}
                    </ColourPicker>
                    {#if renaming === layer.name}
                        <div class="al-rename">
                            <TextField compact aria_label={t('Layer name')} value={layer.name} onblur={finish} onkeydown={rename_keys} />
                        </div>
                    {:else}
                        <div class="al-name" translate="no">{layer.name}</div>
                    {/if}
                    <Button
                        size="xs" compact variant="ghost"
                        icon={layer.hidden ? 'lucide:eye-off' : 'lucide:eye'}
                        aria_label={layer.hidden ? t('Show Layer') : t('Hide Layer')}
                        tooltip={tip('Show or hide the layer')}
                        onclick={(e: MouseEvent) => { e.stopPropagation(); notes.setLayer(layer.name, { hidden: !layer.hidden }, layer.hidden ? t('Show Annotation Layer') : t('Hide Annotation Layer')); }}
                    />
                </div>
            {/each}
        </div>

        {#if active}
            {@const name = active.name}
            <div class="al-fields">
                <NumberField compact slider label={t('Opacity')} value={active.opacity} min={0} max={1} onchange={(v) => notes.setLayer(name, { opacity: v }, t('Layer Opacity'), true)} />
                <NumberField compact integer slider label={t('Thickness')} value={active.thickness} min={PEN_THICKNESS_MIN} max={PEN_THICKNESS_MAX} onchange={(v) => notes.setLayer(name, { thickness: v }, t('Layer Thickness'), true)} />
            </div>
        {/if}
    {/if}
</div>


<style>

    .al {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .al-head {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
    }

    .al-title {
        flex:        1;
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-semibold);
    }

    .al-list {
        display:        flex;
        flex-direction: column;
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-sm);
    }

    .al-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        padding:     var(--space-3xs) var(--space-xs);
        cursor:      default;
        font-size:   var(--font-size-xs);
    }

    .al-row:hover     { background: var(--colour-state-hover); }
    .al-row.is-active { background: var(--colour-list-item-inner-selected); color: var(--colour-list-item-text-selected); }

    .al-swatch {
        display:       block;
        inline-size:   0.85rem;
        block-size:    0.85rem;
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-xs);
    }

    .al-name,
    .al-rename {
        flex:      1;
        min-width: 0;
    }

    .al-name {
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

    .al-fields {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
    }

</style>
