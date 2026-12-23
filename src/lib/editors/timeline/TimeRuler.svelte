<!-- A ruler of time (docs/editors/timeline.md#the-ruler), the Video Sequencer's and the Timeline's,
     and audio's and animation's later: ticks in frames, seconds or steps (`time-units.ts`) at
     least 64 pixels apart, markers with their colours and names when it's given them, and the
     frame played to, said in its units, moved by a transform on a layer of its own so playing
     paints nothing else; a tick's label it covers is hidden, the tick kept. The owner turns
     frames into pixels and handles a press. -->
<script lang="ts">

    import { tip } from '#lib/i18n/i18n.svelte.ts';
    import { said, ticks, type Clock, type Units } from './time-units.ts';

    interface Marker {
        id:     string;
        name:   string;
        frame:  number;
        colour: string;
    }

    interface Props {
        /** The frames in view, and pixels a frame. */
        from:           number;
        to:             number;
        zoom:           number;
        /** A frame's place in pixels from the lane's left edge. */
        x:              (frame: number) => number;
        units:          Units;
        clock:          Clock;
        frame:          number;
        markers?:       Marker[];
        width?:         number;
        onpointerdown?: (e: PointerEvent) => void;
    }

    let { from, to, zoom, x, units, clock, frame, markers = [], width = $bindable(0), onpointerdown }: Props = $props();

    const shown = $derived(ticks(from, to, zoom, units, clock));
    const px = (f: number) => `${x(f)}px`;

    /** The frame's label's width, and a tick's label's character, about: 0.45rem, at the scale. */
    let said_width = $state(0);
    const CHAR_PX = 0.45 * (parseFloat(getComputedStyle(document.documentElement).fontSize) || 16);
    /** A tick's label is hidden where the frame's covers it: it runs from the tick to the right. */
    const covered = (f: number, label: string) => {
        const at = x(frame) - said_width / 2;
        const left = x(f);
        return left < at + said_width + 2 && left + label.length * CHAR_PX + CHAR_PX > at - 2;
    };

</script>

<div class="tl-ruler" role="presentation" bind:clientWidth={width} {onpointerdown}>
    {#each shown as k (k.frame)}
        <div class="tl-tick" style:left={px(k.frame)}><span class="tl-tick-label" class:is-covered={covered(k.frame, k.label)}>{k.label}</span></div>
    {/each}
    {#each markers as m (m.id)}
        <div class="tl-marker" style:left={px(m.frame)} style:--marker-colour={m.colour} data-tooltip={tip('{name}, frame {frame}', { name: m.name, frame: m.frame + 1 })}>
            <span class="tl-marker-name" translate="no">{m.name}</span>
        </div>
    {/each}
    <div class="tl-frame" bind:clientWidth={said_width} style:transform="translateX(calc({px(frame)} - 50%))">{said(frame, units, clock)}</div>
</div>


<style>

    .tl-ruler {
        position: relative;
        flex:     1;
        min-width: 0;
        overflow: hidden;
        cursor:   ew-resize;
    }

    .tl-tick {
        position:     absolute;
        top:          0;
        bottom:       0;
        padding-inline-start: 0.2rem;
        border-inline-start: var(--border-width-sm) solid var(--colour-border-default);
        color:        var(--colour-text-secondary);
        line-height:  1.5rem;
        white-space:  nowrap;
        font-variant-numeric: tabular-nums;
    }

    .tl-tick-label {
        font-size:   inherit;
        line-height: inherit;
    }

    .tl-tick-label.is-covered { visibility: hidden; }

    .tl-frame {
        z-index:       var(--z-raised);
        position:      absolute;
        top:           0.15rem;
        left:          0; /* physical: frames run left to right */
        will-change:   transform;
        padding:       0 0.3rem;
        border-radius: var(--radius-sm);
        background:    var(--colour-accent);
        color:         var(--colour-text-on-primary);
        line-height:   1.2rem;
        white-space:   nowrap;
        font-variant-numeric: tabular-nums;
        pointer-events: none;
    }

    .tl-marker {
        position:     absolute;
        bottom:       0;
        height:       0.6rem;
        border-inline-start: 0.15rem solid var(--marker-colour);
        white-space:  nowrap;
    }

    .tl-marker-name {
        position:    absolute;
        bottom:      0;
        inset-inline-start: 0.2rem;
        font-size:   var(--font-size-xs);
        line-height: 0.8rem;
        color:       var(--colour-text-secondary);
    }

</style>
