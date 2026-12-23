<!-- The header's sidebar button for editors on `EditorBody`. -->
<script lang="ts">

    import HeaderToggles from './HeaderToggles.svelte';
    import { sidebarShown, toggleSidebar } from './EditorBody.svelte';
    import type { AreaLeaf } from './layout.svelte.ts';
    import { tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        area: AreaLeaf;
        /** Its shortcut, when the editor has one. */
        hint?: string;
    }

    let { area, hint }: Props = $props();

</script>

<HeaderToggles sidebar={{ shown: sidebarShown(area), onclick: () => toggleSidebar(area), tooltip: hint ? tip('Sidebar ({key})', { key: hint }) : tip('Sidebar') }} />
