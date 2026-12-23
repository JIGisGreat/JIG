<!-- A placement in the Wiring view (docs/editors/dashboard/wiring.md#the-wiring-view), drawn as a
     node is: its title, then its outputs and events on the right, then its inputs and actions on
     the left, each a socket a link is drawn from or to. Events and actions are diamonds, as they
     carry no value. The dashboard's parameters are a node too, its outputs each parameter
     (`data.title`, no placement), and so is each logic node (`data.n`), whose inputs not wired show
     their own values, as a node's widgets do, and Switch its Type, Compare its Data Type. -->
<script lang="ts">

    import { Handle, Position, type NodeProps } from '@xyflow/svelte';
    import Icon from '#lib/components/Icon.svelte';
    import { socketType } from '#lib/graph/registry.svelte.ts';
    import type { Placement } from './dashboards.svelte.ts';
    import { isArea, isWidget, placementIcon, placementTitle } from './grid-placing.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Select from '#lib/components/Select.svelte';
    import SocketWidget from '#lib/graph/SocketWidget.svelte';
    import { menuValue, offeredOptions, shownValue } from '#lib/graph/sockets.ts';
    import { nodeDef } from '#lib/graph/registry.svelte.ts';
    import type { ResolvedSocket } from '#lib/graph/types.ts';
    import type { DashboardInfo } from './dashboards.svelte.ts';
    import { changeLogic } from './logic-edits.ts';
    import { logicTitle, type PlacementSockets, type Socket } from './placement-sockets.ts';
    import type { LogicNode } from './wiring-logic.ts';

    let { data, selected }: NodeProps = $props();

    const p = $derived(data.p as Placement | undefined);
    const n = $derived(data.n as LogicNode | undefined);
    const s = $derived(data.s as PlacementSockets);
    const def = $derived(n ? nodeDef(n.type) : undefined);
    const header = $derived(n ? 'var(--ne-header-logic)' : !p ? 'var(--ne-header-input)' : isArea(p) ? 'var(--ne-header-system)' : isWidget(p) ? 'var(--ne-header-input)' : 'var(--ne-header-workflows)');
    const title = $derived(n ? logicTitle(n) : p ? placementTitle(p) : (data.title as string));

    /** A logic node's input as a node's widget draws it, from its node's descriptor. */
    function widget(x: Socket): ResolvedSocket {
        const input = def?.inputs.find((i) => i.id === x.id);
        const type = socketType(x.type);
        // Only the options its menu's value offers: Compare's String, Equal and Not Equal.
        const by = input?.options_by_menu;
        const options = input && def && by ? offeredOptions(input, menuValue(def, by.menu, n?.properties, n?.values)) : input?.options;
        return { id: x.id, handle: `in:${x.id}`, name: x.name, label: x.name, type, description: x.description, input: { ...input, options, id: x.id, name: x.name, type: x.type, default: x.default ?? type.default } };
    }

    function setValue(id: string, value: unknown) {
        if (n) void changeLogic(data.d as DashboardInfo, n.id, { values: { ...n.values, [id]: value } }, t('Change Value'));
    }

    function setProperty(id: string, value: string) {
        if (n) void changeLogic(data.d as DashboardInfo, n.id, { properties: { ...n.properties, [id]: value } }, t('Change Type'));
    }
    const empty = $derived(!s.inputs.length && !s.outputs.length && !s.events.length && !s.actions.length);

</script>

{#snippet row(x: Socket, kind: 'out' | 'ev' | 'in' | 'do')}
    {@const right = kind === 'out' || kind === 'ev'}
    {@const event = kind === 'ev' || kind === 'do'}
    <div class="wn-row" class:wn-row--out={right} data-tooltip={x.description || undefined}>
        <Handle
            type={right ? 'source' : 'target'}
            position={right ? Position.Right : Position.Left}
            id="{kind}:{x.id}"
            class="wn-socket {event ? 'wn-socket--event' : ''}"
            style="--wn-socket: {event ? 'var(--ne-event)' : socketType(x.type).colour}"
        />
        {#if kind === 'in' && n && !n.bindings?.[x.id]}
            {@const w = widget(x)}
            <div class="wn-widget nodrag nopan"><SocketWidget socket={w} value={shownValue(w.input, n.values?.[x.id] ?? x.default)} onchange={(v) => setValue(x.id, v)} /></div>
        {:else}
            <span class="wn-name">{x.name}</span>
        {/if}
    </div>
{/snippet}

<div class="wn" class:wn--selected={selected} style="--wn-header: {header}">
    <div class="wn-header">
        <Icon icon={n ? 'lucide:split' : p ? placementIcon(p) : 'lucide:variable'} size="0.85rem" />
        <span class="wn-title">{title}</span>
    </div>
    <div class="wn-body">
        {#each n ? (def?.properties ?? []) : [] as prop (prop.id)}
            <div class="wn-row wn-widget nodrag nopan" data-tooltip={tip.node(prop.description)}>
                <Select compact label={t.node(prop.name, undefined, prop.context)} options={prop.options.map((o) => ({ value: o.value, label: t.node(o.label, undefined, o.context) }))} value={n?.properties?.[prop.id] ?? prop.default} onchange={(o) => o && setProperty(prop.id, o.value)} />
            </div>
        {/each}
        {#each s.outputs as x (x.id)}{@render row(x, 'out')}{/each}
        {#each s.events as x (x.id)}{@render row(x, 'ev')}{/each}
        {#each s.inputs as x (x.id)}{@render row(x, 'in')}{/each}
        {#each s.actions as x (x.id)}{@render row(x, 'do')}{/each}
        {#if empty}<div class="wn-none">—</div>{/if}
    </div>
</div>

<style>

    .wn {
        width:         13rem;
        border-radius: var(--ne-node-radius);
        background:    var(--ne-node-bg);
        border:        var(--border-width-sm) solid var(--ne-node-border);
        box-shadow:    var(--shadow-md);
        font-size:     var(--ne-font-size);
        color:         var(--colour-text-primary);
    }

    .wn--selected { outline: var(--border-width-md) solid var(--ne-node-selected); }

    .wn-header {
        display:       flex;
        align-items:   center;
        gap:           var(--space-2xs);
        height:        var(--ne-row-height);
        padding-inline: var(--space-xs);
        border-radius: calc(var(--ne-node-radius) - 1px) calc(var(--ne-node-radius) - 1px) 0 0;
        background:    color-mix(in srgb, var(--wn-header) 75%, var(--ne-node-bg));
        color:         var(--primitive-neutral-0, #fff);
        font-weight:   var(--font-weight-semibold);
    }

    .wn-title, .wn-name {
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

    .wn-body { padding-block: var(--space-3xs); }

    .wn-row {
        position:       relative;
        display:        flex;
        align-items:    center;
        height:         var(--ne-row-height);
        padding-inline: var(--space-xs);
    }

    .wn-row--out { justify-content: flex-end; }

    .wn-widget {
        flex:      1;
        min-width: 0;
    }

    .wn-none {
        padding-inline: var(--space-xs);
        color:          var(--colour-text-tertiary);
    }

    .wn :global(.wn-socket) {
        width:      var(--ne-socket-size);
        height:     var(--ne-socket-size);
        min-width:  0;
        min-height: 0;
        background: var(--wn-socket);
        border:     1px solid color-mix(in srgb, var(--primitive-neutral-950, #000) 70%, transparent);
    }

    .wn :global(.wn-socket--event) {
        border-radius: 1px;
        transform:     translate(-50%, -50%) rotate(45deg);
    }

    .wn :global(.wn-socket--event.svelte-flow__handle-right) { transform: translate(50%, -50%) rotate(45deg); }

</style>
