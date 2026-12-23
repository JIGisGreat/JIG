<!-- The Add menu's details (docs/editors/node-editor/editing.md#placing-nodes): the node pointed at
     or chosen by key, with its icon in its header's colour, where it's listed, what it does and
     its sockets as the node would be added, from its descriptor; for a group, an asset or an
     agent, what the menu's item and its interface give. -->
<script lang="ts">

    import Icon from '#lib/components/Icon.svelte';
    import type { PopupMenuItem } from '#lib/components/popup-menu.ts';
    import { useEditor } from './context.ts';
    import { defaultColour, nodeIcon } from './icons.ts';
    import { probeNode } from './link-search.ts';
    import { described, nodeDef, resolveSockets, typeLabel, unusedByMenu } from './registry.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        item: PopupMenuItem | null;
        /** Where it's listed ("Media › Generate"). */
        path: string;
    }

    let { item, path }: Props = $props();

    const editor = useEditor();

    const about = $derived.by(() => {
        if (!item) return null;
        const probe = probeNode(editor, item.id);
        const def = probe ? nodeDef(probe.data.type) : undefined;
        const node = !!def && def.kind !== 'group' && nodeDef(item.id) === def;
        let inputs: { id: string; label: string; type: string; colour: string }[] = [];
        let outputs: typeof inputs = [];
        if (probe) {
            const sockets = resolveSockets(probe.data, editor.iface, probe.iface, editor.widgetHints);
            const shown = (list: typeof sockets.inputs, side: 'in' | 'out') =>
                list
                    .filter((s) => !s.virtual && (side === 'out' || !unusedByMenu(probe.data, s, sockets.inputs, () => false)))
                    .map((s) => ({ id: s.handle, label: s.label, type: typeLabel(s.type), colour: s.type.colour }));
            inputs = shown(sockets.inputs, 'in');
            outputs = shown(sockets.outputs, 'out');
        }
        return {
            icon: node ? nodeIcon(def) : item.icon || nodeIcon(def),
            colour: def ? defaultColour(def) : 'var(--colour-text-tertiary)',
            description: node ? described(def!.description) : item.description,
            effects: node ? def!.side_effects : undefined,
            slow: node && !!def!.slow,
            inputs,
            outputs
        };
    });

</script>

{#if item && about}
    <div class="amd">
        <div class="amd-head">
            <div class="amd-icon" style:border-color={about.colour}><Icon icon={about.icon} size="1rem" colour={about.colour} /></div>
            <div class="amd-names">
                <div class="amd-label">{item.label}</div>
                {#if path}<div class="amd-path">{path}</div>{/if}
            </div>
        </div>
        {#if about.description}<div class="amd-text">{about.description}</div>{/if}
        {#if about.effects}<div class="amd-note"><Icon icon="lucide:hard-drive" size="1em" colour="currentColor" /><div>{tip.node(about.effects)}</div></div>{/if}
        {#if about.slow}<div class="amd-note"><Icon icon="lucide:hourglass" size="1em" colour="currentColor" /><div>{t('Usually takes a while')}</div></div>{/if}
        {#each [{ title: t('Inputs'), list: about.inputs }, { title: t('Outputs'), list: about.outputs }] as side (side.title)}
            {#if side.list.length}
                <div class="amd-title">{side.title}</div>
                {#each side.list as s (s.id)}
                    <div class="amd-socket">
                        <div class="amd-dot" style:background={s.colour}></div>
                        <div class="amd-name">{s.label}</div>
                        <div class="amd-type">{s.type}</div>
                    </div>
                {/each}
            {/if}
        {/each}
    </div>
{:else}
    <div class="amd-none">{t('Point at a node to see what it does and what it takes.')}</div>
{/if}

<style>

    .amd {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .amd-head {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        padding-bottom: var(--space-2xs);
    }

    .amd-icon {
        flex:            none;
        display:         flex;
        align-items:     center;
        justify-content: center;
        inline-size:     1.75rem;
        block-size:      1.75rem;
        border-radius:   var(--radius-md);
        border:          var(--border-width-md) solid;
        background:      var(--colour-bg-base);
    }

    .amd-names { min-width: 0; }

    .amd-label {
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-primary);
    }

    .amd-path, .amd-type, .amd-none {
        color: var(--colour-text-tertiary);
    }

    .amd-text {
        white-space: pre-line;
        color:       var(--colour-text-secondary);
    }

    .amd-note {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        color:       var(--colour-text-tertiary);
    }

    .amd-title {
        margin-top:     var(--space-xs);
        font-size:      var(--font-size-2xs);
        font-weight:    var(--font-weight-semibold);
        letter-spacing: 0.02em;
        color:          var(--colour-text-tertiary);
    }

    .amd-socket {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
    }

    .amd-dot {
        flex:          none;
        inline-size:   0.6rem;
        block-size:    0.6rem;
        border-radius: var(--radius-circle);
    }

    .amd-name {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .amd-none { padding: var(--space-xs) 0; }

</style>
