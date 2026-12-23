<!-- Blender's N panel in the node editor: the selected node, the view (frames as bookmarks), or
     the group being edited. The frame,
     its tabs and Editor Settings are the window's (`EditorSidebar`). -->
<script lang="ts" module>

    export type SidebarTab = 'node' | 'view' | 'group';

</script>

<script lang="ts">

    import EditorSidebar, { type SidebarTab as Tab } from '#lib/app/EditorSidebar.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { useEditor } from './context.ts';
    import InterfacePanel from './InterfacePanel.svelte';
    import NodePanel from './NodePanel.svelte';
    import ViewPanel from './ViewPanel.svelte';
    import { nodeSpace } from './NodeEditor.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    const editor = useEditor();

    interface Props {
        area: AreaLeaf;
        /** Select a frame and fit the view to it (the View tab's bookmarks). */
        ongoto: (frame: string) => void;
    }

    let { area, ongoto }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = nodeSpace(area);

    const tabs = $derived<(Tab & { value: SidebarTab })[]>([
        { value: 'node',  label: t('Node'), icon: 'lucide:box' },
        { value: 'view',  label: t('View'), icon: 'lucide:eye' },
        editor.path.length === 1 ? { value: 'group', label: t('Workflow'), icon: 'lucide:workflow' } : { value: 'group', label: t('Group'), icon: 'lucide:boxes' }
    ]);

</script>

<EditorSidebar {area} {tabs} tab={space.tab} ontab={(tab) => (space.tab = tab as SidebarTab)} onclose={() => (space.sidebar = false)} width="17rem">
    {#if space.tab === 'node'}
        <!-- Nodes of a linked group can't be changed here (docs/graph/groups.md#linked-workflows):
             the panel disables its fields, keeping its text and link buttons. -->
        <div class="sb-node">
            <NodePanel {area} />
        </div>
    {:else if space.tab === 'view'}
        <ViewPanel {ongoto} />
    {:else}
        <InterfacePanel />
    {/if}

    {#snippet settings()}
        <div class="sb-settings">
            <Switch compact label={t('Reuse cached results')} checked={space.cache !== false} onchange={(v) => { space.cache = v; }} />
            <Switch compact label={t('Live')} checked={!!space.live} onchange={(v) => { space.live = v; }} />
        </div>
    {/snippet}
</EditorSidebar>

<style>

    .sb-node,
    .sb-settings {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

</style>
