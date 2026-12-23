<!-- The sidebar's Node tab: the selected node's label, its colour, a group's icon, its properties
     and input values through the node's own widgets
     (docs/editors/node-editor/header-and-sidebar.md#toolbar-and-sidebar), the links into its
     multi-input sockets in order (docs/editors/node-editor/nodes-and-links.md#multi-input-sockets),
     its item lists (`ItemListSection`, docs/graph/nodes/item-lists.md), a State zone's saved state
     (`ZoneStatePanel`), and description: its first sentence under the title, then the whole of it
     and its inputs' and outputs', folded (`description.ts`). -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { useEditor } from './context.ts';
    import { described, hasWidget, inHandle, fieldMenu, nodeDef, shownOptions, typeLabel, unusedByMenu } from './registry.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { nodeConnection } from './models.svelte.ts';
    import ColourWidget from './widgets/ColourWidget.svelte';
    import ZoneStatePanel from './ZoneStatePanel.svelte';
    import NodeValues from './NodeValues.svelte';
    import ItemListSection from './ItemListSection.svelte';
    import IconField from '#lib/app/IconField.svelte';
    import { isLinkKey, type GraphEdge } from './editor.svelte.ts';
    import { defaultColour, GROUP_ICON, GROUP_ICONS } from './icons.ts';
    import { cssHex } from '#lib/utils/css_colour.ts';
    import type { ItemsDescriptor, ResolvedSocket } from './types.ts';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { nodeSpace } from './NodeEditor.svelte';
    import { lead, paragraphs, spans } from './description.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    const editor = useEditor();
    // svelte-ignore state_referenced_locally
    const space = nodeSpace(area);

    const selected = $derived(editor.nodes.filter((n) => n.selected));
    const node     = $derived(selected.length === 1 ? selected[0] : undefined);
    const def      = $derived(node ? nodeDef(node.data.type) : undefined);
    const title    = $derived(
        node && def?.kind === 'group' && node.data.group
            ? (editor.groups[node.data.group]?.name ?? editor.typeLabel(def))
            : def && editor.typeLabel(def)
    );

    const stop = (e: KeyboardEvent) => e.stopPropagation();

    const multi = $derived(def?.inputs.filter((i) => i.multi) ?? []);

    // Every input with a widget, linked or not: a linked one's is greyed out (Properties, below).
    // Not those the menu's value doesn't use, hidden as on the node.
    const sockets = $derived(editor.socketsOf(node));
    const is_linked = (handle: string) => !!node && editor.isLinked(node.id, handle);
    const valued  = $derived(
        node ? sockets.inputs.filter((s) => !s.virtual && hasWidget(s) && !unusedByMenu(node.data, s, sockets.inputs, is_linked)) : []
    );
    // What the folds list: the sockets shown on the node, as the node shows them.
    const shown_in  = $derived(node ? sockets.inputs.filter((s) => !s.virtual && !unusedByMenu(node.data, s, sockets.inputs, is_linked)) : []);
    const shown_out = $derived(sockets.outputs.filter((s) => !s.virtual));
    const described_text = $derived(described(def?.description) ?? '');
    const about     = $derived(lead(described_text));

    /** Whether a list is drawn in its panel's fold, by NodeValues, rather than on its own here. */
    const in_fold = (l: ItemsDescriptor) =>
        !!l.panel && !!def?.panels?.some((p) => p.id === l.panel) && !!(def.properties.length || valued.length);

    /** A field list's fields not picked yet, for its + menu
     * (docs/graph/nodes/item-lists.md#field-lists). */
    function unpicked(list: ItemsDescriptor): MenuButtonItem[] {
        const id = node?.id;
        return node && id ? fieldMenu(node.data, list, (f) => editor.pickField(id, list.id, f), nodeConnection(node.data, sockets.inputs, is_linked)) : [];
    }

    // The swatch shows the colour the node has now: its own, else its category's.
    const colour = $derived(node && def ? (node.data.ui.colour ?? cssHex(defaultColour(def))) : '');

    /** A link's row: where it comes from, as the source node's title and socket name. */
    function from(e: GraphEdge): { label: string; colour: string } {
        const src = editor.node(e.source);
        const sock = editor.socket(e.source, e.sourceHandle);
        const title = src ? editor.nodeTitle(src.data) : e.source;
        return { label: sock ? t('{node} › {socket}', { node: title, socket: sock.label }) : title, colour: sock?.type.colour ?? 'var(--colour-text-secondary)' };
    }

    function select_source(e: GraphEdge) {
        editor.nodes = editor.nodes.map((n) => (n.selected === (n.id === e.source) ? n : { ...n, selected: n.id === e.source }));
    }

</script>

{#if !node || !def}
    <div class="sb-muted">
        {selected.length > 1 ? t(['{n} node selected. Select one to edit it.', '{n} nodes selected. Select one to edit it.'], { n: selected.length }) : t('Select a node to edit it here.')}
    </div>
{:else}
    <div class="np-title">{title}</div>
    {#if about.lead}
        <div class="np-description">{@render prose(about.lead)}</div>
    {/if}

    <!-- Blender's node label: shown in the header instead of the name. Keyed so another
         node's label doesn't linger in the field. -->
    {#key node.id}
        <TextField
            compact
            label={t('Label')}
            disabled={editor.readonly}
            value={node.data.ui.label ?? ''}
            onchange={(e) => editor.setUI(node.id, 'label', (e.currentTarget as HTMLInputElement).value.trim() || undefined)}
            onkeydown={(e) => { stop(e); if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur(); }}
        />
    {/key}

    <!-- A frame's background, or another node's header (instead of its category's colour). -->
    {#if def.kind !== 'reroute'}
        <div class="sb-row" class:np-readonly={editor.readonly} inert={editor.readonly}>
            <div class="sb-grow">
                <ColourWidget
                    label={def.kind === 'frame' ? t('Colour') : t('Header Colour')}
                    value={colour}
                    onchange={(v) => editor.setUI(node.id, 'colour', v)}
                />
            </div>
            {#if node.data.ui.colour}
                <Button variant="ghost" size="sm" icon="lucide:rotate-ccw" aria_label={t('Default colour')} tooltip={tip('Default colour')} onclick={() => editor.setUI(node.id, 'colour', undefined)} />
            {/if}
        </div>
    {/if}

    <!-- The pass a zone's body shows, view state only
         (docs/graph/zones/inspecting-and-editing.md#inspecting-a-pass); not a State zone's, whose
         body runs once. -->
    {#if def.kind === 'zone_output' && !def.keeps}
        <div class="sb-row" data-tooltip={tip("The pass whose values the zone's body shows, from 0, at the next run")}>
            <div class="sb-grow">
                <NumberField
                    compact
                    integer
                    label={t('Inspection Index')}
                    min={0}
                    disabled={editor.readonly}
                    value={node.data.ui.inspect ?? 0}
                    onchange={(v) => editor.setUI(node.id, 'inspect', Math.max(0, Math.round(v)) || undefined)}
                />
            </div>
        </div>
    {/if}

    <!-- A group's icon, shown by every instance of it (docs/graph/groups.md#definitions-and-instances). -->
    {#if def.kind === 'group' && node.data.group && editor.groups[node.data.group]}
        {@const gid = node.data.group}
        <div class="sb-row">
            <div class="sb-grow">
                <IconField
                    compact
                    label={t('Group Icon')}
                    title={t('Icon for “{name}”', { name: editor.groups[gid].name })}
                    icons={GROUP_ICONS}
                    icon={editor.groups[gid].icon ?? ''}
                    colour={editor.groups[gid].icon_colour ?? ''}
                    placeholder={GROUP_ICON}
                    none={t('Default Icon')}
                    none_tip={tip('Its instances show the group icon')}
                    disabled={editor.readonly || isLinkKey(gid)}
                    onchange={(icon, colour) => editor.setGroupIcon(gid, icon, colour)}
                />
            </div>
            {#if (editor.groups[gid].icon || editor.groups[gid].icon_colour) && !isLinkKey(gid)}
                <Button variant="ghost" size="sm" icon="lucide:rotate-ccw" aria_label={t('Default icon')} tooltip={tip('Default icon')} disabled={editor.readonly} onclick={() => editor.setGroupIcon(gid, '')} />
            {/if}
        </div>
    {/if}

    <!-- Blender's Properties panel: the node's structural properties, then its inputs' values. -->
    {#if def.properties.length || valued.length}
        <div class="sb-section">
            <div class="sb-section-head"><span>{t('Properties')}</span></div>
            {#each def.properties as p (p.id)}
                <Select
                    compact
                    label={t.node(p.name, undefined, p.context)}
                    disabled={editor.readonly}
                    value={String(node.data.properties[p.id] ?? p.default)}
                    options={shownOptions(p.options)}
                    onchange={(o) => o && editor.setProperty(node.id, p.id, o.value)}
                />
            {/each}
            <NodeValues {node} {valued} inputs={sockets.inputs} {from} select={select_source} menu={unpicked} />
        </div>
    {/if}

    {#each multi as inp (inp.id)}
        {@const links = editor.linksInto(node.id, inHandle(inp.id))}
        <div class="sb-section">
            <div class="sb-section-head">
                <span data-tooltip={described(inp.description)}>{t.node(inp.name, undefined, inp.context)}</span>
            </div>
            {#each links as e, i (e.id)}
                {@const f = from(e)}
                <div class="sb-row">
                    <span class="sb-dot" style="--sb-dot: {f.colour}"></span>
                    <div class="sb-grow np-link">
                        <Button variant="ghost" size="sm" compact tooltip={tip('Select the node it comes from')} onclick={() => select_source(e)}>{f.label}</Button>
                    </div>
                    <Button variant="ghost" size="sm" icon="lucide:chevron-up" aria_label={t('Move up')} disabled={editor.readonly || i === 0} onclick={() => editor.moveLink(e.id, -1)} />
                    <Button variant="ghost" size="sm" icon="lucide:chevron-down" aria_label={t('Move down')} disabled={editor.readonly || i === links.length - 1} onclick={() => editor.moveLink(e.id, 1)} />
                    <Button variant="ghost" size="sm" icon="lucide:trash-2" aria_label={t('Remove the link from {source}', { source: f.label })} disabled={editor.readonly} onclick={() => editor.removeEdges([e.id])} />
                </div>
            {:else}
                <div class="sb-muted">{t('No links. Link outputs into the socket; their order is the order here.')}</div>
            {/each}
        </div>
    {/each}

    {#each def.items.filter((l) => !in_fold(l)) as list (list.id)}
        <ItemListSection node={node.id} {list} menu={() => unpicked(list)} />
    {/each}

    <!-- What a State zone keeps between runs
         (docs/graph/zones/inspecting-and-editing.md#in-the-node-editor). -->
    {#if def.keeps && def.items[0]}
        <ZoneStatePanel node={node.id} items={editor.itemsOf(node.id, def.items[0].id)} />
    {/if}

    <!-- Folded, as Preferences' sections, so a long description isn't a wall of text; kept open
         or folded with the area as other nodes are selected. -->
    <div class="np-folds">
        {#if about.more}
            {@render fold('Description', t('Description'), description)}
        {/if}
        {#if shown_in.length}
            {@render fold('Inputs', t('Inputs'), socket_list, shown_in)}
        {/if}
        {#if shown_out.length}
            {@render fold('Outputs', t('Outputs'), socket_list, shown_out)}
        {/if}
    </div>
{/if}

{#snippet prose(text: string)}
    {#each spans(text) as sp, i (i)}{#if sp.code}<code>{sp.text}</code>{:else}{sp.text}{/if}{/each}
{/snippet}

<!-- A fold, kept open or folded under `key`, its English title, as the title is translated. -->
{#snippet fold(key: string, title: string, body: import('svelte').Snippet<[ResolvedSocket[]]>, list: ResolvedSocket[] = [])}
    <CollapsibleSection
        compact
        {title}
        open={!!space.opened?.[key]}
        ontoggle={(open) => (space.opened = { ...space.opened, [key]: open })}
    >
        {@render body(list)}
    </CollapsibleSection>
{/snippet}

{#snippet description()}
    {#each paragraphs(described_text) as p, i (i)}
        <div class="np-para">{@render prose(p)}</div>
    {/each}
{/snippet}

<!-- Each socket's name and type, as its tooltip has them, and its description. -->
{#snippet socket_list(list: ResolvedSocket[])}
    <div class="np-sockets">
        {#each list as s (s.handle)}
            <div class="np-socket"><span class="sb-dot" style="--sb-dot: {s.type.colour}"></span>{s.label} <span class="np-type">{typeLabel(s.type)}</span></div>
            {#if s.description}<div class="np-socket-about">{@render prose(s.description)}</div>{/if}
        {/each}
    </div>
{/snippet}

<style>

    .np-title { font-weight: var(--font-weight-semibold); font-size: var(--font-size-sm); }

    /* A link's source, as a button that fills the row and cuts its text short. */
    .np-link :global(button) { width: 100%; justify-content: flex-start; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

    /* A field of a read-only group whose widget has no disabled state of its own. */
    .np-readonly { opacity: var(--opacity-50, 0.5); }

    .np-description { color: var(--colour-text-secondary); }

    .np-description code,
    .np-folds code {
        font-family: var(--font-family-mono);
        font-size:   0.95em;
    }

    .np-folds { overflow-wrap: anywhere; }
    .np-para + .np-para { margin-top: var(--space-xs); }

    .np-sockets { display: flex; flex-direction: column; }

    .np-socket {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        margin-top:  var(--space-xs);
        color:       var(--colour-text-primary);
    }

    .np-socket:first-child { margin-top: 0; }
    .np-socket-about { margin-block: var(--space-3xs) 0; margin-inline: calc(var(--ne-socket-size) + var(--space-xs)) 0; }
    .np-type { color: var(--colour-text-tertiary); }

</style>
