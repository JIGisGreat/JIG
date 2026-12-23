<!-- The Sequencer's sidebar (docs/editors/sequencer.md#the-sidebar), as Blender's: Strip, the active
     strip's fields, or the cross-dissolve chosen's (its Length, and its frames before and after
     the cut, with Delete) (its name, Mute and Linked, where it is: channel, start, length and offset,
     its Volume or Colour, and its file), and Sequence, the sequence's (frame rate, size, range,
     Tempo and Steps per Beat) with Proxy Size. Each change is the edit its node makes, sent once a drag on a field settles,
     so a drag is one undo step. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import ColourPicker from '#lib/components/ColourPicker.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import Select from '#lib/components/Select.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { baseName, canShowInFileBrowser, showInFileBrowser, wholePath } from '../files/files.svelte.ts';
    import { changeSequence, changeStrips, changeTransitions } from './sequence-edits.ts';
    import { remove, type Editing } from './sequencer-menus.ts';
    import type { Sequencer } from './sequencer.svelte.ts';
    import { isPicture, timed, type Strip, type Transition } from './strips.ts';

    interface Props {
        sq:      Sequencer;
        editing: Editing;
    }

    let { sq, editing }: Props = $props();

    const tr = $derived(sq.transition);

    const s = $derived(sq.active);
    const info = $derived(sq.info);

    /** Values being dragged, shown until they're sent and the answer comes. */
    let drafts = $state<Record<string, number>>({});
    let timers: Record<string, ReturnType<typeof setTimeout>> = {};

    /** A field's change, sent once it settles: `send` gets the last value. */
    function settle(key: string, value: number, send: (v: number) => Promise<unknown>) {
        drafts[key] = value;
        clearTimeout(timers[key]);
        timers[key] = setTimeout(() => {
            void send(value).finally(() => { delete drafts[key]; });
        }, 400);
    }

    const shown = (key: string, value: number) => drafts[key] ?? value;

    const strip = (name: string, changes: Record<string, unknown>) => (x: Strip) => changeStrips(sq, name, [x.id], changes);

    function where(x: Strip, field: 'channel' | 'start' | 'length' | 'offset', v: number) {
        settle(`${x.id}:${field}`, v, (n) => strip(t('Change Strip'), { [field]: n })(x));
    }

    function dissolve(x: Transition, field: 'length' | 'before' | 'after', v: number) {
        settle(`${x.id}:${field}`, v, (n) => changeTransitions(sq, [x.id], { [field]: n }));
    }

    /** A strip's name, or its file's, as the channels show it. */
    const named = (id: string) => {
        const x = sq.strip(id);
        return x ? x.name || (x.source ? baseName(x.source) : x.colour) : id;
    };

    function setting(field: string, v: number) {
        settle(`seq:${field}`, v, (n) => changeSequence(sq, { [field]: n }));
    }

    const sizes = $derived([
        { value: '0', label: t('Automatic') },
        ...[25, 50, 75, 100].map((n) => ({ value: String(n), label: t('{n}%', { n }) }))
    ]);

</script>

{#if sq.space.tab === 'sequence'}
    {#if info}
        <CollapsibleSection compact title={t('Sequence')} open>
            <div class="ss-fields">
                <NumberField compact label={t('Frame Rate')} min={1} max={240} step={1} precision={3} value={shown('seq:frame_rate', info.frame_rate)} onchange={(v) => setting('frame_rate', v)} />
                <NumberField compact integer label={t('Width')} min={0} max={16384} value={shown('seq:width', info.width)} onchange={(v) => setting('width', v)} />
                <NumberField compact integer label={t('Height')} min={0} max={16384} value={shown('seq:height', info.height)} onchange={(v) => setting('height', v)} />
                <NumberField compact integer label={t('Start')} min={1} value={shown('seq:start', info.start) + 1} onchange={(v) => setting('start', v - 1)} />
                <NumberField compact integer label={t('End')} min={0} value={shown('seq:end', info.end)} onchange={(v) => setting('end', v)} />
            </div>
            <div class="ss-note">{t('Width and Height 0 take the first picture’s size. End 0 ends it with its last strip.')}</div>
        </CollapsibleSection>
        <CollapsibleSection compact title={t('Steps')} open>
            <div class="ss-fields">
                <NumberField compact label={t('Tempo')} min={1} max={1000} step={1} precision={2} value={shown('seq:tempo', info.tempo)} onchange={(v) => setting('tempo', v)} />
                <NumberField compact integer label={t('Steps per Beat')} min={1} max={64} value={shown('seq:steps_per_beat', info.steps_per_beat)} onchange={(v) => setting('steps_per_beat', v)} />
            </div>
        </CollapsibleSection>
        <CollapsibleSection compact title={t('Proxy')} open>
            <Select compact label={t('Proxy Size')} options={sizes} value={String(sq.space.proxy)} tooltip={t('The size proxies are made at for the Preview: Automatic is the smallest at least 640 pixels wide. A file the browser plays as it is needs none.')} onchange={(o) => o && (sq.space.proxy = Number(o.value))} />
        </CollapsibleSection>
    {:else}
        <div class="esb-empty">{t('No sequence open.')}</div>
    {/if}
{:else if tr}
    {@const x = tr}
    {@const picture = !!sq.strip(x.a) && isPicture(sq.strip(x.a)!)}
    <CollapsibleSection compact title={picture ? t('Cross-dissolve') : t('Crossfade')} open>
        <div class="ss-fields">
            <NumberField compact integer label={t('Length')} min={1} value={shown(`${x.id}:length`, x.length)} onchange={(v) => dissolve(x, 'length', v)} />
            <NumberField compact integer label={t('Before the Cut')} min={0} value={shown(`${x.id}:before`, x.before)} onchange={(v) => dissolve(x, 'before', v)} />
            <NumberField compact integer label={t('After the Cut')} min={0} value={shown(`${x.id}:after`, x.after)} onchange={(v) => dissolve(x, 'after', v)} />
        </div>
        <div class="ss-note">{t('From {a} to {b}: frames {start} to {end}.', { a: named(x.a), b: named(x.b), start: (sq.strip(x.a)?.end ?? 0) - x.before + 1, end: (sq.strip(x.a)?.end ?? 0) + x.after })}</div>
        <div class="ss-actions">
            <Button size="xs" compact variant="outline" icon="lucide:trash-2" tooltip={tip('Delete ({key})', { key: t('X', null, 'key') })} onclick={() => remove(editing)}>{t('Delete')}</Button>
        </div>
    </CollapsibleSection>
{:else if s}
    {@const x = s}
    <CollapsibleSection compact title={t('Strip')} open>
        <div class="ss-fields">
            <TextField compact label={t('Name')} value={x.name} onchange={(e) => void strip(t('Rename Strip'), { name: (e.target as HTMLInputElement).value })(x)} />
            <Switch compact label={t('Mute')} checked={x.mute} onchange={(on) => void strip(on ? t('Mute Strips') : t('Unmute Strips'), { mute: on })(x)} />
            <Switch compact label={t('Linked')} checked={!!x.link} disabled={!x.link} onchange={(on) => { if (!on) void strip(t('Unlink Strips'), { linked: false })(x); }} />
            {#if x.kind === 'colour'}
                <ColourPicker compact label={t('Colour')} value={x.colour} onchange={(c) => void strip(t('Change Colour'), { colour: c.slice(0, 7) })(x)} />
            {/if}
            {#if x.kind === 'sound'}
                <NumberField compact slider label={t('Volume')} min={0} max={100} soft_max={2} step={0.1} precision={2} value={shown(`${x.id}:volume`, x.volume)} onchange={(v) => settle(`${x.id}:volume`, v, (n) => strip(t('Change Volume'), { volume: n })(x))} />
            {/if}
        </div>
    </CollapsibleSection>
    <CollapsibleSection compact title={t('Time')} open>
        <div class="ss-fields">
            <NumberField compact integer label={t('Channel')} min={1} max={128} value={shown(`${x.id}:channel`, x.channel)} onchange={(v) => where(x, 'channel', v)} />
            <NumberField compact integer label={t('Start')} min={1} value={shown(`${x.id}:start`, x.start) + 1} onchange={(v) => where(x, 'start', v - 1)} />
            <NumberField compact integer label={t('Duration')} min={1} value={shown(`${x.id}:length`, x.length)} onchange={(v) => where(x, 'length', v)} />
            {#if timed(x)}
                <NumberField compact integer label={t('Offset')} min={0} value={shown(`${x.id}:offset`, x.offset)} onchange={(v) => where(x, 'offset', v)} />
            {/if}
        </div>
        <div class="ss-note">{t('Frames {start} to {end}, track {track}.', { start: x.start + 1, end: x.end, track: x.track })}</div>
    </CollapsibleSection>
    {#if x.source}
        <CollapsibleSection compact title={t('Source')} open>
            <div class="ss-path" translate="no">{x.source}</div>
            {#if canShowInFileBrowser()}<Button size="xs" compact variant="outline" icon="lucide:folder-search" onclick={() => x.source && void wholePath(x.source).then((p) => showInFileBrowser(p, false))}>{t('Show in File Browser')}</Button>{/if}
        </CollapsibleSection>
    {/if}
{:else}
    <div class="esb-empty">{t('No strip active. Click one, or a cross-dissolve, to see its fields.')}</div>
{/if}


<style>

    .ss-fields {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .ss-note,
    .ss-path {
        margin-top: var(--space-xs);
        color:      var(--colour-text-tertiary);
        font-size:  var(--font-size-xs);
    }

    .ss-actions { margin-top: var(--space-xs); }

    .ss-path {
        margin-bottom: var(--space-xs);
        word-break:    break-all;
    }

</style>
