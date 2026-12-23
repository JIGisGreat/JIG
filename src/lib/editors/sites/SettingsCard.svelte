<!-- A titled group of the Settings view's fields (docs/editors/sites/settings.md#settings): a card
     that closes, as a Preferences panel is (docs/editors/preferences/layout.md#layout), open while
     it's shown until closed. -->
<script lang="ts">

    import type { Snippet } from 'svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import Panel from '#lib/components/Panel.svelte';

    interface Props {
        title:        string;
        description?: string;
        children?:    Snippet;
    }

    let { title, description, children }: Props = $props();

</script>

<Panel padding="0 var(--space-md)">
    <CollapsibleSection {title} {description} open divider={false}>
        <div class="sc">{@render children?.()}</div>
    </CollapsibleSection>
</Panel>

<style>

    .sc {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        padding-bottom: var(--space-md);
    }

</style>
