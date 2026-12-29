<!-- The settings of the interface item selected in the Group tab's tree
     (docs/graph/groups.md#the-interface): a socket's name, type, description, panel and, for an
     input, its default and, at the top level, whether a tool's model may leave it out; a panel's
     name, description and toggle. A behaviour's fixed socket shows its name and type, and only its
     default can change. -->
<script lang="ts">

    import Checkbox from '#lib/components/Checkbox.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { useEditor } from './context.ts';
    import { described, registry, socketType, typeLabel, widgetHints } from './registry.svelte.ts';
    import SocketWidget from './SocketWidget.svelte';
    import type { IfaceRow } from './interface-tree.ts';
    import type { InterfaceSocket, ResolvedSocket } from './types.ts';

    interface Props {
        /** The selected row, if there's one. */
        row: IfaceRow | null;
    }

    let { row }: Props = $props();

    const editor = useEditor();

    const at_root = $derived(editor.path.length === 1);
    const types = $derived(registry.types);
    const panels = $derived(editor.iface.panels ?? []);
    const panel_options = $derived([{ value: '', label: t('None') }, ...panels.map((p) => ({ value: p.id, label: p.name }))]);
    /** What can be a panel's toggle: a Boolean input in it, as Blender's panel toggle. */
    const toggles = (panel: string) => [
        { value: '', label: t('None') },
        ...editor.iface.inputs.filter((s) => s.panel === panel && s.type === 'bool' && !editor.isFixed('inputs', s.id)).map((s) => ({ value: s.id, label: s.name }))
    ];

    function as_socket(sock: InterfaceSocket): ResolvedSocket {
        const type = socketType(sock.type);
        const name = at_root ? t('Value') : t('Default');
        return {
            id: sock.id,
            handle: '',
            name,
            label: name,
            type,
            input: {
                id: sock.id,
                name: sock.name,
                type: sock.type,
                default: type.default,
                // Options, suggestions and multi-line come from what it's linked to inside the group.
                ...widgetHints(type, editor.widgetHints(editor.groupId, sock.id))
            }
        };
    }

    const stop = (e: KeyboardEvent) => e.stopPropagation();

</script>

{#if row?.sock && row.item.kind === 'socket'}
    {@const sock = row.sock}
    {@const side = row.item.side}
    {@const fixed = editor.isFixed(side, sock.id)}
    <div class="is" role="group" aria-label={t('Socket settings')}>
        {#if fixed}
            <div class="sb-row" data-tooltip={described(sock.description)}>
                <span class="sb-dot" style="--sb-dot: {socketType(sock.type).colour}"></span>
                <div class="sb-grow is-fixed">{t.node(sock.name)}</div>
                <span class="is-type">{typeLabel(socketType(sock.type))}</span>
            </div>
        {:else}
            <TextField
                compact
                label={t('Name')}
                value={sock.name}
                oninput={(e) => editor.updateInterfaceSocket(side, sock.id, { name: (e.currentTarget as HTMLInputElement).value })}
                onkeydown={stop}
            />
            <Select
                compact
                label={t('Type')}
                value={sock.type}
                options={types.map((type) => ({ value: type.id, label: typeLabel(type) }))}
                onchange={(o) => o && editor.updateInterfaceSocket(side, sock.id, { type: o.value })}
            />
            <TextField
                compact
                label={t('Description')}
                placeholder={t('Tooltip')}
                value={sock.description ?? ''}
                onchange={(e) => editor.updateInterfaceSocket(side, sock.id, { description: (e.currentTarget as HTMLInputElement).value || undefined })}
                onkeydown={stop}
            />
            {#if panels.length}
                <Select
                    compact
                    label={t('Panel')}
                    value={sock.panel ?? ''}
                    options={panel_options}
                    onchange={(o) => o && editor.updateInterfaceSocket(side, sock.id, { panel: o.value || undefined })}
                />
            {/if}
        {/if}
        {#if side === 'inputs' && socketType(sock.type).widget}
            {@const s = as_socket(sock)}
            <SocketWidget
                socket={s}
                value={sock.default ?? s.type.default}
                onchange={(v) => editor.updateInterfaceSocket('inputs', sock.id, { default: v })}
            />
        {/if}
        {#if side === 'inputs' && at_root && !fixed}
            <!-- With a default that isn't empty, a tool's model may leave it out whatever's set. -->
            {@const already = sock.default != null && sock.default !== ''}
            <Checkbox
                compact
                label={t('Optional')}
                tooltip={already
                    ? tip('Its default isn’t empty, so a model may leave it out already')
                    : tip('A model using the workflow as a tool may leave it out, and it keeps its default')}
                disabled={already}
                checked={already || (sock.optional ?? false)}
                onchange={(v) => editor.updateInterfaceSocket('inputs', sock.id, { optional: v || undefined })}
            />
        {/if}
    </div>
{:else if row?.panel}
    {@const panel = row.panel}
    <div class="is" role="group" aria-label={t('Panel settings')}>
        <TextField
            compact
            label={t('Name')}
            value={panel.name}
            oninput={(e) => editor.updateInterfacePanel(panel.id, { name: (e.currentTarget as HTMLInputElement).value })}
            onkeydown={stop}
        />
        <TextField
            compact
            label={t('Description')}
            placeholder={t('Tooltip')}
            value={panel.description ?? ''}
            onchange={(e) => editor.updateInterfacePanel(panel.id, { description: (e.currentTarget as HTMLInputElement).value || undefined })}
            onkeydown={stop}
        />
        <div data-tooltip={tip('A Boolean input in the panel, drawn in its header')}>
            <Select
                compact
                label={t('Toggle')}
                value={panel.toggle ?? ''}
                options={toggles(panel.id)}
                onchange={(o) => o && editor.updateInterfacePanel(panel.id, { toggle: o.value || undefined })}
            />
        </div>
    </div>
{/if}

<style>

    .is {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .is-fixed {
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

    .is-type { color: var(--colour-text-tertiary); }

</style>
