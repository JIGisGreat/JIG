<!-- The Timeline's body (docs/editors/timeline.md#the-body), Blender's: the ruler along the top in
     the area's units; under it a line at each of its ticks and an overview of the strips
     (`StripOverview.svelte`), the frames outside its range shaded, and the playhead; along the
     bottom its markers, coloured and named, selected brighter, one renamed in place. Gestures are `timeline.svelte.ts`'s. Frames run left to right whatever the
     language, so it's laid out `ltr`. -->
<script lang="ts">

    import { tick } from 'svelte';
    import Icon from '#lib/components/Icon.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { changeMarkers } from '../sequencer/sequence-edits.ts';
    import type { Marker } from '../sequencer/strips.ts';
    import StripOverview from './StripOverview.svelte';
    import TimeRuler from './TimeRuler.svelte';
    import type { Timeline } from './timeline.svelte.ts';

    interface Props {
        tl: Timeline;
        /** A marker's right-click, or the markers' row's with none. */
        oncontext: (e: MouseEvent, marker: Marker | null) => void;
    }

    let { tl, oncontext }: Props = $props();

    let root = $state<HTMLDivElement>();
    $effect(() => { tl.root = root; });

    const info = $derived(tl.info);
    const px = (frame: number) => `${tl.x(frame)}px`;

    // A marker renamed in place: its field focused as it opens.
    const fieldId = $derived(`tl-rename-${tl.area.id}`);
    const renamed = $derived(tl.markers.find((m) => m.id === tl.renaming));
    $effect(() => {
        if (!tl.renaming) return;
        void tick().then(() => {
            const el = document.getElementById(fieldId) as HTMLInputElement | null;
            el?.focus();
            el?.select();
        });
    });

    function finish(e: Event, keep: boolean) {
        const id = tl.renaming;
        tl.renaming = null;
        const name = (e.target as HTMLInputElement).value.trim();
        const m = info?.markers.find((x) => x.id === id);
        if (keep && m && name && name !== m.name) void changeMarkers(tl, t('Rename Marker'), [m.id], { name });
    }

    function key(e: KeyboardEvent) {
        if (e.key === 'Enter') finish(e, true);
        else if (e.key === 'Escape') finish(e, false);
        else return;
        e.preventDefault();
        e.stopPropagation();
    }

</script>

<div
    class="tlb"
    dir="ltr"
    role="presentation"
    bind:this={root}
    onpointermove={(e) => tl.moveTo(e)}
    onpointerup={() => tl.release()}
    onwheel={(e) => tl.wheel(e)}
>
    <div class="tlb-top">
        <TimeRuler
            from={tl.view.from} to={tl.view.to} zoom={tl.space.zoom} x={tl.x}
            units={tl.space.units} clock={tl.clock} frame={tl.player.frame}
            bind:width={tl.width} onpointerdown={(e) => tl.press(e)}
        />
    </div>
    <div class="tlb-main" role="presentation" onpointerdown={(e) => tl.press(e)}>
        {#if info}
            <div class="tlb-out" style:left="0" style:width={`max(0px, ${px(info.start)})`}></div>
            <div class="tlb-out" style:left={`max(0px, ${px(info.end)})`} style:right="0"></div>
            <StripOverview {tl} />
        {/if}
    </div>
    <div class="tlb-markers" role="listbox" aria-label={t('Markers')} tabindex="-1" onpointerdown={(e) => tl.pressMarkerRow(e)} oncontextmenu={(e) => oncontext(e, null)}>
        {#each tl.markers as m (m.id)}
            <div
                class="tlb-marker"
                class:picked={tl.picked.has(m.id)}
                class:moving={m.moving}
                role="option"
                aria-selected={tl.picked.has(m.id)}
                tabindex="-1"
                style:left={px(m.frame)}
                style:--marker-colour={m.colour}
                data-tooltip={m.run ? (m.allowed ? tip('{name}, frame {frame}: runs a workflow', { name: m.name, frame: m.frame + 1 }) : tip('{name}, frame {frame}: runs a workflow once allowed', { name: m.name, frame: m.frame + 1 })) : tip('{name}, frame {frame}', { name: m.name, frame: m.frame + 1 })}
                onpointerdown={(e) => tl.pressMarker(e, m)}
                ondblclick={() => (tl.renaming = m.id)}
                oncontextmenu={(e) => { e.stopPropagation(); if (!tl.picked.has(m.id)) tl.select([m.id]); oncontext(e, m); }}
            >
                {#if m.run}<Icon icon="lucide:zap" size="0.7rem" colour={m.allowed ? 'currentColor' : 'var(--colour-text-tertiary)'} />{/if}
                <span class="tlb-marker-name" translate="no">{m.name}</span>
            </div>
        {/each}
        {#if renamed}
            <div class="tlb-rename" style:left={px(renamed.frame)}>
                <TextField compact id={fieldId} aria_label={t('Marker name')} value={renamed.name} onkeydown={key} onblur={(e) => finish(e, true)} />
            </div>
        {/if}
    </div>
    <div class="tlb-playhead" style:transform="translateX({px(tl.player.frame)})"></div>
</div>


<style>

    .tlb {
        position:       relative;
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-width:      0;
        min-height:     0;
        overflow:       hidden;
        user-select:    none;
    }

    .tlb-top {
        display:       flex;
        flex:          none;
        height:        1.5rem;
        border-bottom: var(--border-width-sm) solid var(--colour-border-default);
        background:    var(--colour-bg-surface);
    }

    .tlb-main {
        position:  relative;
        flex:      1;
        min-height: 1rem;
        contain:   strict;
        cursor:    ew-resize;
    }

    .tlb-out {
        position:   absolute;
        top:        0;
        bottom:     0;
        background: color-mix(in srgb, var(--colour-bg-subtle) 70%, transparent);
    }

    .tlb-markers {
        position:   relative;
        flex:       none;
        height:     1.6rem;
        border-top: var(--border-width-sm) solid var(--colour-border-default);
        background: color-mix(in srgb, var(--colour-bg-surface) 60%, transparent);
    }

    .tlb-marker {
        position:    absolute;
        top:         0;
        bottom:      0;
        padding-left: 0.5rem; /* physical: beside the marker's line */
        border-left: 0.15rem solid var(--marker-colour); /* physical: on its frame */
        display:     flex;
        align-items: center;
        gap:         0.15rem;
        white-space: nowrap;
        cursor:      grab;
        opacity:     0.75;
    }

    .tlb-marker.picked {
        opacity:     1;
        font-weight: var(--font-weight-semibold);
    }

    .tlb-marker.moving {
        border-left-style: dashed; /* physical: on its frame */
    }

    .tlb-marker::before {
        content:    '';
        position:   absolute;
        top:        0.15rem;
        left:       -0.4rem; /* physical: centred on its line */
        width:      0.6rem;
        height:     0.6rem;
        transform:  rotate(45deg);
        background: var(--marker-colour);
        outline:    var(--border-width-sm) solid var(--colour-border-default);
    }

    .tlb-marker-name {
        font-size:   var(--font-size-xs);
        line-height: 1.6rem;
        color:       var(--colour-text-primary);
    }

    .tlb-rename {
        position: absolute;
        bottom:   0.1rem;
        width:    10rem;
        z-index:  var(--z-raised);
    }

    .tlb-playhead {
        position:       absolute;
        top:            0;
        bottom:         0;
        left:           0; /* physical: frames run left to right */
        width:          0.1rem;
        background:     var(--colour-accent);
        will-change:    transform;
        pointer-events: none;
    }

</style>
