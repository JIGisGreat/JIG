<!-- The canvas header's toolbar and sidebar buttons, as every editor's. -->
<script lang="ts">

    import HeaderToggles from '../HeaderToggles.svelte';
    import type { AreaLeaf } from '../layout.svelte.ts';
    import { canvasSpace } from './canvas.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = canvasSpace(area);

</script>

<HeaderToggles
    toolbar={{ shown: space.toolbar, onclick: () => (space.toolbar = !space.toolbar), tooltip: tip('Toolbar: the annotate tools and what can be added ({key})', { key: t('T', null, 'key') }) }}
    sidebar={{ shown: space.sidebar, onclick: () => (space.sidebar = !space.sidebar), tooltip: tip('Sidebar: frames and Editor Settings ({key})', { key: t('N', null, 'key') }) }}
/>
