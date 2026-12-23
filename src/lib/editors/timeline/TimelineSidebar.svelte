<!-- The Timeline's sidebar (docs/editors/timeline.md#the-sidebar): Marker, the active marker's Name,
     Frame and Colour, and the workflow it runs as playback passes it (`MarkerRunFields`);
     Playback, the sequence's range, Tempo and Steps per Beat, and what the area counts in. Each change is the edit its node makes, a field dragged sent once it settles, so
     a drag is one undo step. -->
<script lang="ts">

    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import SegmentedControl from '#lib/components/SegmentedControl.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { changeMarkers, changeSequence } from '../sequencer/sequence-edits.ts';
    import MarkerRunFields from './MarkerRunFields.svelte';
    import { markerColours } from './timeline-menus.ts';
    import type { Timeline } from './timeline.svelte.ts';
    import type { Units } from './time-units.ts';

    interface Props {
        tl: Timeline;
    }

    let { tl }: Props = $props();

    const m = $derived(tl.active);
    const info = $derived(tl.info);

    /** Values being dragged, shown until they're sent and the answer comes. */
    let drafts = $state<Record<string, number>>({});
    let timers: Record<string, ReturnType<typeof setTimeout>> = {};

    function settle(key: string, value: number, send: (v: number) => Promise<unknown>) {
        drafts[key] = value;
        clearTimeout(timers[key]);
        timers[key] = setTimeout(() => {
            void send(value).finally(() => { delete drafts[key]; });
        }, 400);
    }

    const shown = (key: string, value: number) => drafts[key] ?? value;
    const setting = (field: string, v: number) => settle(`seq:${field}`, v, (n) => changeSequence(tl, { [field]: n }));

    const colours = $derived(markerColours().map((c) => ({ ...c, icon: 'lucide:circle', icon_colour: c.value })));
    const units = $derived([
        { value: 'frames', label: t('Frames', null, 'video') },
        { value: 'seconds', label: t('Seconds') },
        { value: 'steps', label: t('Steps') }
    ]);

</script>

{#if tl.space.tab === 'playback'}
    {#if info}
        <CollapsibleSection compact title={t('Range')} open>
            <div class="tls-fields">
                <NumberField compact integer label={t('Start')} min={1} value={shown('seq:start', info.start) + 1} onchange={(v) => setting('start', v - 1)} />
                <NumberField compact integer label={t('End')} min={0} value={shown('seq:end', info.end)} onchange={(v) => setting('end', v)} />
            </div>
            <div class="tls-note">{t('End 0 ends it with its last strip.')}</div>
        </CollapsibleSection>
        <CollapsibleSection compact title={t('Steps')} open>
            <div class="tls-fields">
                <SegmentedControl compact aria_label={t('Count in')} options={units} value={tl.space.units} onchange={(v) => (tl.space.units = v as Units)} />
                <NumberField compact label={t('Tempo')} min={1} max={1000} step={1} precision={2} value={shown('seq:tempo', info.tempo)} onchange={(v) => setting('tempo', v)} />
                <NumberField compact integer label={t('Steps per Beat')} min={1} max={64} value={shown('seq:steps_per_beat', info.steps_per_beat)} onchange={(v) => setting('steps_per_beat', v)} />
            </div>
        </CollapsibleSection>
    {:else}
        <div class="esb-empty">{t('No sequence shown.')}</div>
    {/if}
{:else if m}
    {@const x = m}
    <CollapsibleSection compact title={t('Marker')} open>
        <div class="tls-fields">
            <TextField compact label={t('Name')} value={x.name} onchange={(e) => void changeMarkers(tl, t('Rename Marker'), [x.id], { name: (e.target as HTMLInputElement).value })} />
            <NumberField compact integer label={t('Frame')} min={1} value={shown(`${x.id}:frame`, x.frame) + 1} onchange={(v) => settle(`${x.id}:frame`, v, (n) => changeMarkers(tl, t('Move Marker'), [x.id], { frame: n - 1 }))} />
            <Select compact label={t('Colour')} options={colours} value={x.colour} onchange={(o) => o && void changeMarkers(tl, t('Change Colour'), [x.id], { colour: o.value })} />
        </div>
    </CollapsibleSection>
    <CollapsibleSection compact title={t('Run')} open>
        <MarkerRunFields {tl} marker={x} />
    </CollapsibleSection>
{:else}
    <div class="esb-empty">{t('No marker active. Click one to see its fields, or add one with M.')}</div>
{/if}


<style>

    .tls-fields {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .tls-note {
        margin-top: var(--space-xs);
        color:      var(--colour-text-tertiary);
        font-size:  var(--font-size-xs);
    }

</style>
