<!-- The Sequencer's ruler (docs/editors/sequencer.md#the-channels), along the top of its channels:
     the shared `TimeRuler` in the area's units, with the sequence's markers and the frame played
     to; a press or drag moves the playhead (`timeline-view.svelte.ts`). Its lane's width is the
     channels' lanes'. -->
<script lang="ts">

    import TimeRuler from '../timeline/TimeRuler.svelte';
    import type { Sequencer } from './sequencer.svelte.ts';
    import { clockOf } from './strips.ts';
    import type { TimelineView } from './timeline-view.svelte.ts';

    interface Props {
        sq:   Sequencer;
        view: TimelineView;
    }

    let { sq, view }: Props = $props();

    const clock = $derived(clockOf(sq.info));

</script>

<div class="st-ruler">
    <div class="tr-label"></div>
    <TimeRuler
        from={view.view.from} to={view.view.to} zoom={sq.space.zoom} x={view.x}
        units={sq.space.units} {clock} frame={sq.player.frame} markers={sq.info?.markers}
        bind:width={view.width} onpointerdown={(e) => view.pressRuler(e)}
    />
</div>


<style>

    .st-ruler {
        display:       flex;
        flex:          none;
        height:        1.5rem;
        border-bottom: var(--border-width-sm) solid var(--colour-border-default);
        background:    var(--colour-bg-surface);
    }

    .tr-label {
        flex:              none;
        width:             var(--st-gutter);
        border-inline-end: var(--border-width-sm) solid var(--colour-border-default);
    }

</style>
