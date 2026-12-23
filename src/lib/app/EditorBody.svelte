<!-- The body of an editor whose sidebar is Editor Settings (Info, the Terminal, Chats,
     Preferences), with a tab of its own when it has one to show (Preferences' Model): its
     content, and the sidebar beside it when shown
     (docs/editors/window/toolbar-and-sidebar.md#editor-settings). `SidebarToggle` and `sidebarItem`
     show and hide it. -->
<script lang="ts" module>

    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { editorSettings, type AreaLeaf } from './layout.svelte.ts';

    export const sidebarShown = (area: AreaLeaf) => !!area.settings?.[area.type]?.sidebar;

    export function toggleSidebar(area: AreaLeaf): void {
        const s = editorSettings(area);
        s.sidebar = !s.sidebar;
    }

    /** View › Sidebar. */
    export const sidebarItem = (area: AreaLeaf, keys?: string): MenuButtonItem => ({
        id: 'sidebar', label: t('Sidebar'), keys, checked: sidebarShown(area), onclick: () => toggleSidebar(area)
    });

</script>

<script lang="ts">

    import type { Snippet } from 'svelte';
    import EditorSidebar, { type SidebarTab } from './EditorSidebar.svelte';

    interface Props {
        area:      AreaLeaf;
        children:  Snippet;
        /** The editor's own settings, above View. */
        settings?: Snippet;
        /** A tab of the editor's own, and what it shows (EditorSidebar's `tabs` and `children`). */
        tabs?:     SidebarTab[];
        panel?:    Snippet;
        width?:    `${number}rem`;
    }

    let { area, children, settings, tabs, panel, width = '16rem' }: Props = $props();

</script>

<div class="eb">
    <div class="eb-main">
        {@render children()}
    </div>
    {#if sidebarShown(area)}
        <EditorSidebar {area} onclose={() => toggleSidebar(area)} {width} {settings} {tabs}>{@render panel?.()}</EditorSidebar>
    {/if}
</div>

<style>

    .eb {
        display:    flex;
        flex:       1;
        min-height: 0;
        min-width:  0;
    }

    .eb-main {
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-width:      0;
        min-height:     0;
    }

</style>
