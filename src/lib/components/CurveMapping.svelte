<!-- A curve mapping edited as Blender's curve widget (docs/graph/nodes/input-widgets.md#curves):
     Tone, the channels' tabs, Zoom In and Out, Clipping and the Tools menu over the curve
     (`CurveGraph.svelte`), and under it the selected points' handle type, X and Y, and Delete.
     The value is the Curve socket's; the view and the selection are this widget's own. -->
<script lang="ts">

    import Button from './Button.svelte';
    import CurveGraph from './CurveGraph.svelte';
    import MenuButton from './MenuButton.svelte';
    import NumberField from './NumberField.svelte';
    import Popover from './Popover.svelte';
    import SegmentedControl from './SegmentedControl.svelte';
    import Select from './Select.svelte';
    import Switch from './Switch.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { line, makeTable, normalize, type CurveMapping, type CurvePoint, type Handle } from '#lib/utils/curve_map.ts';
    import { clipped, remove, removable, sorted, viewOf, zoomed, type View } from '#lib/utils/curve_edit.ts';

    interface Props {
        value:     unknown;
        /** Its channels' kind, `rgb`; without one, the curves the value has. */
        kind?:     string;
        label:     string;
        /** Offers Film-like tone, as Blender's compositor's RGB Curves does. */
        tone?:     boolean;
        disabled?: boolean;
        onchange:  (value: CurveMapping) => void;
    }

    let { value, kind, label, tone = false, disabled = false, onchange }: Props = $props();

    const mapping = $derived(normalize(value, kind));
    const keys = $derived(Object.keys(mapping.curves));
    const film = $derived(tone && mapping.tone === 'film_like');

    let picked = $state('');
    // Film-like tone uses the combined curve alone, so it's the one shown.
    const key = $derived(film ? keys[0] : keys.includes(picked) ? picked : keys[0]);
    const points = $derived(mapping.curves[key]);
    const table = $derived(makeTable(points, mapping.clip, mapping.extend === 'extrapolated'));

    let chosen = $state(new Set<number>());
    const selected = $derived(new Set([...chosen].filter((i) => i < points.length)));
    let view_set: View | null = $state(null);
    const view = $derived(view_set ?? viewOf(mapping.clip));

    // Blender's channel names and curve colours.
    const CHANNEL: Record<string, { label: string; name: () => string; colour: string }> = {
        c: { label: 'C', name: () => tip('Combined channels'), colour: 'var(--colour-text-primary)' },
        r: { label: 'R', name: () => tip('Red channel'), colour: '#e66a6a' },
        g: { label: 'G', name: () => tip('Green channel'), colour: '#6ac46a' },
        b: { label: 'B', name: () => tip('Blue channel'), colour: '#6a8ce6' },
    };
    const tabs = $derived(keys.map((k) => ({ value: k, label: CHANNEL[k]?.label ?? k.toUpperCase() })));

    const change = (m: Partial<CurveMapping>) => onchange({ ...mapping, ...m });
    const setPoints = (pts: CurvePoint[]) => change({ curves: { ...mapping.curves, [key]: pts } });

    function edit(pts: CurvePoint[], sel: Set<number>) {
        chosen = sel;
        if (pts !== points) setPoints(pts);
    }

    const active = $derived(selected.size ? points[Math.min(...selected)] : undefined);
    const handle = $derived.by(() => {
        const kinds = new Set([...selected].map((i) => points[i].handle ?? 'auto'));
        return kinds.size === 1 ? [...kinds][0] : '';
    });

    function setHandle(h: string) {
        setPoints(points.map((p, i) => {
            if (!selected.has(i)) return p;
            const { handle: _, ...rest } = p;
            return h === 'auto' ? rest : { ...rest, handle: h as Handle };
        }));
    }

    /** The selected points moved by what the active one's X or Y changed by, as Blender's fields. */
    function shift(axis: 'x' | 'y', to: number) {
        if (!active) return;
        const d = to - active[axis];
        const out = sorted(points.map((p, i) => (selected.has(i) ? clipped({ ...p, [axis]: p[axis] + d }, mapping.clip) : p)), selected);
        edit(out.points, out.selected);
    }

    function setClip(field: keyof CurveMapping['clip'], v: number | boolean) {
        change({ clip: { ...mapping.clip, [field]: v } });
    }

    const tools = () => [
        { id: 'view', label: t('Reset View'), onclick: () => (view_set = null) },
        { id: 'horizontal', label: t('Extend Horizontal'), checked: mapping.extend === 'horizontal', separator: true, onclick: () => change({ extend: 'horizontal' }) },
        { id: 'extrapolated', label: t('Extend Extrapolated'), checked: mapping.extend === 'extrapolated', onclick: () => change({ extend: 'extrapolated' }) },
        {
            id: 'reset', label: t('Reset Curve'), separator: true,
            onclick: () => { chosen = new Set(); setPoints(mapping.clip.use ? [{ x: mapping.clip.min_x, y: mapping.clip.min_y }, { x: mapping.clip.max_x, y: mapping.clip.max_y }] : line()); },
        },
    ];

    const HANDLES = $derived([
        { value: 'auto', label: t('Auto Handle'), icon: 'lucide:spline' },
        { value: 'vector', label: t('Vector Handle'), icon: 'lucide:chevron-up' },
        { value: 'auto_clamped', label: t('Auto Clamped Handle'), icon: 'lucide:waves' },
    ]);

</script>

<div class="cm nodrag" role="group" aria-label={label} inert={disabled}>
    {#if tone}
        <Select
            compact
            label={t('Tone')}
            value={mapping.tone}
            options={[{ value: 'standard', label: t('Standard') }, { value: 'film_like', label: t('Film-like') }]}
            onchange={(o) => o && change({ tone: o.value as CurveMapping['tone'] })}
        />
    {/if}
    <div class="cm-row">
        {#if !film && keys.length > 1}
            <div class="cm-tabs" data-tooltip={CHANNEL[key]?.name()}>
                <SegmentedControl compact aria_label={t('Channel')} options={tabs} value={key} onchange={(k) => { picked = k; chosen = new Set(); }} />
            </div>
        {/if}
        <div class="cm-tools">
            <Button variant="ghost" size="xs" icon="lucide:zoom-in" tooltip={tip('Zoom In')} onclick={() => (view_set = zoomed(view, 0.7692, mapping.clip))} />
            <Button variant="ghost" size="xs" icon="lucide:zoom-out" tooltip={tip('Zoom Out')} onclick={() => (view_set = zoomed(view, 1.3, mapping.clip))} />
            <Popover width="14rem" align="end">
                {#snippet trigger()}
                    <Button variant="ghost" size="xs" icon="lucide:crop" tooltip={tip('Clipping')} />
                {/snippet}
                <div class="cm-clip">
                    <Switch compact label={t('Use Clipping')} checked={mapping.clip.use} onchange={(v) => setClip('use', v)} />
                    <NumberField compact label={t('Min X')} value={mapping.clip.min_x} step={0.1} disabled={!mapping.clip.use} onchange={(v) => setClip('min_x', v)} />
                    <NumberField compact label={t('Min Y')} value={mapping.clip.min_y} step={0.1} disabled={!mapping.clip.use} onchange={(v) => setClip('min_y', v)} />
                    <NumberField compact label={t('Max X')} value={mapping.clip.max_x} step={0.1} disabled={!mapping.clip.use} onchange={(v) => setClip('max_x', v)} />
                    <NumberField compact label={t('Max Y')} value={mapping.clip.max_y} step={0.1} disabled={!mapping.clip.use} onchange={(v) => setClip('max_y', v)} />
                </div>
            </Popover>
            <MenuButton size="xs" icon="lucide:ellipsis-vertical" aria_label={t('Tools')} tooltip={tip('Tools')} items={tools} />
        </div>
    </div>
    <CurveGraph
        {points}
        {table}
        {selected}
        {view}
        clip={mapping.clip}
        colour={CHANNEL[key]?.colour ?? 'var(--colour-text-primary)'}
        label={CHANNEL[key]?.name() ?? key}
        onedit={edit}
        onview={(v) => (view_set = v)}
    />
    {#if active}
        <div class="cm-row">
            <SegmentedControl compact icon_only aria_label={t('Handle Type')} options={HANDLES} value={handle} onchange={setHandle} />
            <Button variant="ghost" size="xs" icon="lucide:x" tooltip={tip('Delete points')} disabled={!removable(points, selected)} onclick={() => { const out = remove(points, selected); edit(out.points, out.selected); }} />
        </div>
        <NumberField compact label={t('X')} value={active.x} step={0.01} precision={3} onchange={(v) => shift('x', v)} />
        <NumberField compact label={t('Y')} value={active.y} step={0.01} precision={3} onchange={(v) => shift('y', v)} />
    {/if}
</div>

<style>

    .cm {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        width:          100%;
        min-width:      0;
        padding-block:  var(--space-2xs);
    }

    .cm-row {
        display:         flex;
        align-items:     center;
        justify-content: space-between;
        gap:             var(--space-2xs);
        min-width:       0;
    }

    .cm-tabs { flex: 1; min-width: 0; }

    .cm-tools {
        display:             flex;
        align-items:         center;
        margin-inline-start: auto;
    }

    .cm-clip {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        padding:        var(--space-xs);
    }

</style>
