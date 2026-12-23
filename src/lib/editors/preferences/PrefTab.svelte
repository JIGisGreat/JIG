<!-- One inner tab's panels on a Preferences page (pages.ts names which it holds): drawn while
     it's the tab shown, or while Preferences is searched. -->
<script lang="ts">

    import type { Snippet } from 'svelte';
    import { tabShown } from './PrefPage.svelte';

    interface Props {
        id:        string;
        children?: Snippet;
    }

    let { id, children }: Props = $props();

    const tabs = tabShown();

</script>

{#if !tabs || tabs.drawn(id)}{@render children?.()}{/if}
