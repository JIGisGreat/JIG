<!-- One Preferences page, telling its panels which page they're on (PrefSection's key), since
     while searching every page is drawn, not only the one shown. A page of several parts has
     inner tabs (pages.ts), the one shown kept with the Preferences that shows it; while searching
     there are none, and every tab's panels that match are shown
     (docs/editors/preferences/layout.md#layout). -->
<script lang="ts" module>

    import { getContext, setContext } from 'svelte';

    const TAB = Symbol('preferences-tab');

    interface TabShown {
        /** Whether a tab's panels are drawn: the one shown, or every one while searching. */
        drawn: (id: string) => boolean;
    }

    export const tabShown = () => getContext<TabShown | undefined>(TAB);

</script>

<script lang="ts">

    import type { Snippet } from 'svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import Tabs from '#lib/components/Tabs.svelte';
    import { pageInfo } from './pages.ts';
    import { providePage, usePanels } from './PrefSection.svelte';

    interface Props {
        page:      string;
        children?: Snippet;
    }

    let { page, children }: Props = $props();

    // svelte-ignore state_referenced_locally
    providePage(page);

    const panels = usePanels();
    const tabs = $derived(pageInfo(page)?.tabs ?? []);
    const searching = $derived(!!panels?.search.query.trim());
    const shown = $derived(tabs.find((tb) => tb.id === panels?.state.tabs?.[page])?.id ?? tabs[0]?.id);

    setContext<TabShown>(TAB, { drawn: (id) => searching || id === shown });

    function pick(id: string) {
        // Changed in place: opened on its own, the tabs are the session's (preferences.tabs).
        if (!panels) return;
        if (!panels.state.tabs) panels.state.tabs = {};
        panels.state.tabs[page] = id;
    }

</script>

{#if tabs.length > 1 && !searching}
    <div class="pp-tabs">
        <Tabs aria_label={t('{page} tabs', { page: pageInfo(page)?.label ?? page })} items={tabs.map((tb) => ({ value: tb.id, label: tb.label }))} value={shown} onchange={pick} />
    </div>
{/if}
<div class="pp-body">{@render children?.()}</div>

<style>

    .pp-tabs { margin-bottom: var(--space-md); }

    /* The cards in a column, a little apart, so each reads as its own. */
    .pp-body {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

</style>
