<!-- The sidebar's Group tab: the interface of the group on the canvas
     (docs/graph/model.md#special-nodes) as one tree of its sockets and panels, the selected
     item's settings below it (docs/graph/groups.md#the-interface). At the root, these are the
     workflow's parameters and results. -->
<script lang="ts">

    import SegmentedControl from '#lib/components/SegmentedControl.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { useEditor } from './context.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import AssetPanel from './AssetPanel.svelte';
    import InterfaceSettings from './InterfaceSettings.svelte';
    import InterfaceTree from './InterfaceTree.svelte';
    import { activeRow, interfaceRows } from './interface-tree.ts';

    const editor = useEditor();

    const at_root = $derived(editor.path.length === 1);
    const rows = $derived(interfaceRows(editor.iface, editor.interfaceFolded));
    const active = $derived(activeRow(rows, editor.interfaceActive));

    const stop = (e: KeyboardEvent) => e.stopPropagation();

</script>


<AssetPanel />

<!-- A linked group can't be changed here (docs/graph/groups.md#linked-workflows). -->
<div class="ip" inert={editor.readonly}>
{#if at_root}
    <!-- What the workflow is for (docs/ai/agents/behaviours.md). -->
    <SegmentedControl
        compact
        options={[{ value: 'workflow', label: t('Workflow') }, { value: 'behaviour', label: t('Behaviour') }]}
        value={editor.usage}
        onchange={(v) => editor.setUsage(v as 'workflow' | 'behaviour')}
    />
    {#if editor.usage === 'behaviour'}
        <div class="sb-muted">
            {t("A behaviour: Agent Input gives it a chat's turn and the agent's settings, and Agent Output takes its reply. Inputs added here are an agent's Other Settings; outputs added here go on a Group Output, and each turn keeps them beside the reply.")}
        </div>
    {/if}
{/if}
{#if !at_root}
    <TextField
        compact
        label={t('Name')}
        value={editor.groups[editor.groupId]?.name ?? ''}
        oninput={(e) => editor.setGroupName(editor.groupId, (e.currentTarget as HTMLInputElement).value)}
        onkeydown={stop}
    />
{/if}

<div class="sb-section">
    <div class="sb-section-head"><span>{at_root ? t('Workflow interface') : t('Interface')}</span></div>
    <InterfaceTree {rows} {active} />
</div>
<InterfaceSettings row={active} />
</div>

<style>

    .ip {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

    /* Read-only (a linked group, a locked workflow): greyed out, as Blender draws what can't be
       changed, so its fields and + / − don't read as ones to use. */
    .ip[inert] {
        opacity: 0.45;
        filter:  grayscale(1);
    }

</style>
