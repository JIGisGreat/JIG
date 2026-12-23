<!-- The tool picker (docs/ai/tools/choosing-tools.md): what an agent can use, in three sections.
     Nodes: node types, or whole Add-menu categories. Workflows: workflow assets, whole catalogues,
     and other agents. MCP: a server's tool, or every tool of a server. Each entry has its
     approval setting, and can expand to set inputs, which are then fixed and hidden from the
     model. The total says how much the schemas cost in every call. It edits a `tools` value; a
     Tools socket's widget and the agent form both use it. Its Add menus are `tool-menus.ts`. -->
<script lang="ts">

    import { line_start } from '#lib/utils/popup_style.ts';
    import { untrack } from 'svelte';

    import Button from '#lib/components/Button.svelte';
    import Checkbox from '#lib/components/Checkbox.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import PopupMenu, { type PopupMenuItem } from '#lib/components/PopupMenu.svelte';
    import Select from '#lib/components/Select.svelte';
    import { cataloguePath, libraryAssets, refreshLibrary } from '#lib/editors/assets/library.svelte.ts';
    import { loadServers, mcp } from '#lib/editors/preferences/mcp.svelte.ts';
    import { nodeIcon } from '#lib/graph/icons.ts';
    import { described, nodeDef, nodeLabel, registry, socketType } from '#lib/graph/registry.svelte.ts';
    import SocketWidget from '#lib/graph/SocketWidget.svelte';
    import type { ResolvedSocket } from '#lib/graph/types.ts';
    import {
        APPROVALS, describeTools, findAgent, loadAgents, type Approval, type ToolEntry, type ToolInfo, type ToolInput
    } from './agents.svelte.ts';
    import { every, everyTool, mcpMenu, nodeMenu, serverTools, workflowMenu, type ServerTools } from './tool-menus.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { engineText } from '#lib/app/errors.ts';

    interface Props {
        value:    ToolEntry[];
        onchange: (value: ToolEntry[]) => void;
        readonly?: boolean;
    }

    let { value, onchange, readonly = false }: Props = $props();

    void refreshLibrary();
    void loadAgents();
    if (!mcp.loaded) void loadServers();

    // Why a tool can't be used, in the language shown.
    const why = (info?: ToolInfo) => (info?.why ? engineText(info.why, info.why_said, t.engine) : undefined);

    // What the value gives the model, from the engine.
    let infos = $state<ToolInfo[]>([]);
    $effect(() => {
        const entries = $state.snapshot(value) as ToolEntry[];
        let stale = false;
        void describeTools(entries).then((t) => { if (!stale) infos = t; });
        return () => { stale = true; };
    });

    const usable = $derived(infos.filter((t) => t.available));
    const size = $derived(usable.reduce((n, t) => n + t.size, 0));

    // Every node type as a tool, once, so the menu can grey out those a model can't use.
    let node_infos = $state<Map<string, ToolInfo>>(new Map());
    let nodes_asked = false;
    function describeNodes() {
        if (nodes_asked) return;
        nodes_asked = true;
        const entries = registry.nodes.filter((n) => n.kind === 'node').map((n): ToolEntry => ({ kind: 'node', ref: n.id }));
        void describeTools(entries).then((t) => (node_infos = new Map(t.map((i) => [i.ref, i]))));
    }

    // An `mcp` entry is one tool (`<server>/<tool>`) or every tool of a server.
    const single = (e: ToolEntry) => e.kind === 'node' || e.kind === 'workflow' || e.kind === 'agent' || (e.kind === 'mcp' && e.ref.includes('/'));
    const keyOf = (e: ToolEntry) => (e.kind === 'agent' ? `agent:${e.ref.replace(/^agent:/, '')}` : `${e.kind}:${e.ref}`);
    // A whole server has an entry's info only when it can't be reached, to say why.
    const infoOf = (e: ToolEntry) => (single(e) || e.kind === 'mcp' ? infos.find((t) => t.key === keyOf(e)) : undefined);
    const serverName = (id: string) => mcp.list.find((s) => s.id === id)?.name ?? id;

    type Section = 'nodes' | 'workflows' | 'mcp';
    const sections = $derived(([
        { id: 'nodes', title: t('Nodes'), kinds: ['node', 'category'] },
        { id: 'workflows', title: t('Workflows'), kinds: ['workflow', 'catalogue', 'agent'] },
        { id: 'mcp', title: t('MCP'), kinds: ['mcp'] }
    ] as { id: Section; title: string; kinds: string[] }[]).map((s) => ({ ...s, entries: value.map((e, i) => ({ e, i })).filter(({ e }) => s.kinds.includes(e.kind)) })));

    function label(e: ToolEntry): string {
        if (e.kind === 'node') return nodeLabel(e.ref, nodeDef(e.ref)?.label) ?? e.ref;
        if (e.kind === 'category') return every(e.ref);
        if (e.kind === 'catalogue') {
            const path = cataloguePath(e.ref);
            if (!path) return e.children === false ? t('Every workflow in a catalogue that’s gone') : t('Every workflow in a catalogue that’s gone and inside');
            return e.children === false ? t('Every workflow in {catalogue}', { catalogue: path }) : t('Every workflow in {catalogue} and inside', { catalogue: path });
        }
        if (e.kind === 'agent') return findAgent(e.ref)?.name ?? infoOf(e)?.label ?? t('An agent that’s gone');
        if (e.kind === 'mcp') {
            const [server, tool] = [e.ref.split('/')[0], e.ref.split('/').slice(1).join('/')];
            return tool ? (infos.find((i) => i.key === keyOf(e) && i.available)?.label ?? `${tool} (${serverName(server)})`) : everyTool(serverName(server));
        }
        return libraryAssets().find((a) => a.key === e.ref)?.name ?? infoOf(e)?.label ?? e.ref;
    }

    /** The node's own socket a tool's input is, for its context. */
    const socketOf = (e: ToolEntry, input: ToolInput) => nodeDef(e.ref)?.inputs.find((i) => i.id === input.socket);

    /** An input of the tool as it's drawn: a node's is the engine's, translated. */
    const inputName = (e: ToolEntry, input: ToolInput) => (e.kind === 'node' ? t.node(input.name, undefined, socketOf(e, input)?.context) : input.name);

    function icon(e: ToolEntry): string {
        if (e.kind === 'node') return nodeIcon(nodeDef(e.ref));
        if (e.kind === 'category') return 'lucide:folder';
        if (e.kind === 'catalogue') return 'lucide:library';
        if (e.kind === 'agent') return findAgent(e.ref)?.icon || 'lucide:bot';
        if (e.kind === 'mcp') return e.ref.includes('/') ? 'lucide:plug' : 'lucide:server';
        return 'lucide:workflow';
    }

    // ── Changing entries ────────────────────────────────────────────────────

    const plain = () => $state.snapshot(value) as ToolEntry[];

    function change(i: number, patch: Partial<ToolEntry>) {
        onchange(plain().map((e, j) => (j === i ? { ...e, ...patch } : e)));
    }

    function remove(i: number) {
        onchange(plain().filter((_, j) => j !== i));
    }

    function add(e: ToolEntry) {
        if (value.some((x) => x.kind === e.kind && x.ref === e.ref)) return;
        onchange([...plain(), e]);
    }

    let expanded = $state<number | null>(null);

    function setInput(i: number, input: ToolInput, on: boolean) {
        const set = { ...(value[i].set ?? {}) };
        if (on) set[input.socket] = input.default ?? socketType(input.type).default;
        else delete set[input.socket];
        change(i, { set });
    }

    function setValue(i: number, socket: string, v: unknown) {
        change(i, { set: { ...(value[i].set ?? {}), [socket]: v } });
    }

    const asSocket = (e: ToolEntry, input: ToolInput): ResolvedSocket => {
        const type = socketType(input.type);
        return {
            id: input.socket,
            handle: '',
            name: input.name,
            label: inputName(e, input),
            type,
            input: {
                id: input.socket,
                name: input.name,
                type: input.type,
                default: input.default ?? type.default,
                ...(input.options ? { options: input.options.map((o) => ({ value: o, label: e.kind === 'node' ? t.node(o, undefined, socketOf(e, input)?.options?.find((x) => x.value === o)?.context) : o })) } : {})
            }
        };
    };

    // ── Adding ───────────────────────────────────────────────────────────────

    let menu = $state<{ x: number; y: number; items: PopupMenuItem[]; kind: Section } | null>(null);

    // Each server's tools, listed as the MCP menu opens (each server started or reached).
    let listed = $state<ServerTools[] | null>(null);
    let listing = 0;

    function open(kind: Section, e: MouseEvent) {
        const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
        if (kind === 'nodes') describeNodes();
        if (kind === 'mcp') {
            listed = null;
            const mine = ++listing;
            void serverTools($state.snapshot(mcp.list)).then((got) => { if (mine === listing) listed = got; });
        }
        const items = kind === 'nodes' ? nodeMenu(node_infos) : kind === 'mcp' ? mcpMenu(mcp.list, null) : workflowMenu();
        menu = { x: line_start(r), y: r.bottom + 2, items, kind };
    }

    function pick(item: PopupMenuItem) {
        const [kind, ...rest] = item.id.split(':');
        const ref = rest.join(':');
        if (kind === 'node' || kind === 'category' || kind === 'workflow' || kind === 'catalogue' || kind === 'agent' || kind === 'mcp') {
            add({ kind, ref, approval: 'default' } as ToolEntry);
        }
    }

    // Rebuild the node menu once every node type has been described. Only `node_infos` is a
    // dependency: reading `menu` here too would make setting it run this again, forever.
    $effect(() => {
        if (!node_infos.size) return;
        untrack(() => { if (menu?.kind === 'nodes') menu = { ...menu, items: nodeMenu(node_infos) }; });
    });

    // And the MCP menu once its servers' tools are listed.
    $effect(() => {
        if (!listed) return;
        const got = listed;
        untrack(() => { if (menu?.kind === 'mcp') menu = { ...menu, items: mcpMenu(mcp.list, got) }; });
    });

</script>

<div class="tp" class:tp--readonly={readonly} inert={readonly}>
    {#each sections as section (section.id)}
        <div class="tp-section">
            <div class="tp-head">
                <span>{section.title}</span>
                <Button size="xs" compact variant="ghost" icon="lucide:plus" onclick={(e) => open(section.id, e)}>
                    {section.id === 'nodes' ? t('Add Node') : section.id === 'mcp' ? t('Add MCP Tool') : t('Add Workflow')}
                </Button>
            </div>
            {#each section.entries as { e, i } (`${e.kind}:${e.ref}`)}
                {@const info = infoOf(e)}
                <div class="tp-entry" class:is-off={info && !info.available}>
                    <div class="tp-row">
                        <Icon icon={icon(e)} size="0.85rem" colour="var(--colour-text-secondary)" />
                        <div class="tp-label" data-tooltip={why(info) ?? (e.kind === 'node' ? described(nodeDef(e.ref)?.description) : info?.description) ?? undefined}>{label(e)}</div>
                        {#if info?.side_effects.length}
                            <span class="tp-badge" role="img" aria-label={info.side_effects.map((s) => t.node(s)).join('\n')} data-tooltip={info.side_effects.map((s) => t.node(s)).join('\n')}><Icon icon="lucide:pencil" size="0.7rem" /></span>
                        {/if}
                        {#if single(e) && info?.inputs.length}
                            <Button size="xs" compact variant={expanded === i ? 'solid' : 'ghost'} icon="lucide:sliders-horizontal"
                                aria_label={t('Set inputs')} tooltip={e.set && Object.keys(e.set).length ? tip('Set: {n}', { n: Object.keys(e.set).length }) : tip('Set inputs')}
                                onclick={() => (expanded = expanded === i ? null : i)} />
                        {/if}
                        <Button size="xs" compact variant="ghost" icon="lucide:x" aria_label={t('Remove {name}', { name: label(e) })} onclick={() => remove(i)} />
                    </div>
                    {#if info && !info.available}
                        <div class="tp-why">{why(info)}</div>
                    {/if}
                    <div class="tp-row tp-row--sub">
                        <div class="tp-approval">
                            <Select compact label={t('Ask')} value={e.approval ?? 'default'} options={APPROVALS}
                                onchange={(o) => o && change(i, { approval: o.value as Approval })} />
                        </div>
                        {#if e.set && Object.keys(e.set).length}
                            <div class="tp-set" data-tooltip={Object.entries(e.set).map(([k, v]) => `${k} = ${JSON.stringify(v)}`).join('\n')}>
                                {t(['{n} set', '{n} set'], { n: Object.keys(e.set).length })}
                            </div>
                        {/if}
                        {#if e.kind === 'catalogue'}
                            <Checkbox compact label={t('Inside too')} checked={e.children !== false} onchange={(v) => change(i, { children: v })} />
                        {/if}
                    </div>
                    {#if expanded === i && info}
                        <div class="tp-inputs">
                            <div class="tp-hint">{t("A set input has a fixed value, and the model doesn't see it.")}</div>
                            {#each info.inputs as input (input.socket)}
                                {@const isSet = !!e.set && input.socket in e.set}
                                <div class="tp-input">
                                    <Checkbox compact label={inputName(e, input)} checked={isSet || !!input.secret} disabled={input.secret}
                                        onchange={(v) => setInput(i, input, v)} />
                                    {#if isSet && socketType(input.type).widget}
                                        <SocketWidget socket={asSocket(e, input)} value={e.set?.[input.socket]} onchange={(v) => setValue(i, input.socket, v)} />
                                    {:else if input.secret && !isSet}
                                        <div class="tp-why">{t('Secret: set it before the model can use this.')}</div>
                                    {/if}
                                </div>
                            {/each}
                        </div>
                    {/if}
                </div>
            {:else}
                <div class="tp-hint">{section.id === 'nodes' ? t('No nodes.') : section.id === 'mcp' ? t('No MCP tools.') : t('No workflows or agents.')}</div>
            {/each}
        </div>
    {/each}
    <div class="tp-total">
        {usable.length ? t(['{n} tool · about {tokens} tokens a call', '{n} tools · about {tokens} tokens a call'], { n: usable.length, tokens: Math.round(size / 4) }) : t(['{n} tool', '{n} tools'], { n: 0 })}
    </div>
</div>

{#if menu}
    <PopupMenu compact searchable title={menu.kind === 'nodes' ? t('Add Node') : menu.kind === 'mcp' ? t('Add MCP Tool') : t('Add Workflow')} x={menu.x} y={menu.y} items={menu.items} onpick={pick} onclose={() => (menu = null)} />
{/if}

<style>

    .tp {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        min-width:      0;
        font-size:      var(--font-size-xs);
    }

    .tp--readonly { opacity: 0.6; }

    .tp-section {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .tp-head {
        display:         flex;
        align-items:     center;
        justify-content: space-between;
        color:           var(--colour-text-secondary);
        font-weight:     var(--font-weight-semibold);
    }

    .tp-entry {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
        padding:        var(--space-2xs) var(--space-xs);
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-md);
        background:     var(--colour-bg-base);
    }

    .tp-entry.is-off { opacity: 0.7; }

    .tp-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        min-width:   0;
    }

    .tp-row--sub { flex-wrap: wrap; }

    .tp-label {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

    .tp-approval { flex: 1; min-width: 9rem; }

    .tp-badge {
        display: inline-flex;
        color:   var(--colour-feedback-warning);
    }

    .tp-set { color: var(--colour-text-tertiary); }

    .tp-why {
        color:     var(--colour-feedback-warning-text, var(--colour-text-tertiary));
        font-size: var(--font-size-2xs, var(--font-size-xs));
    }

    .tp-inputs {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        padding-top:    var(--space-2xs);
        border-top:     var(--border-width-sm) dashed var(--colour-border-default);
    }

    .tp-input {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
    }

    .tp-hint  { color: var(--colour-text-tertiary); }
    .tp-total { color: var(--colour-text-tertiary); text-align: end; }

</style>
