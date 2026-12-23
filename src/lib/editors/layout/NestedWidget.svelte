<!-- A Widget component (docs/editors/layout-editor/interface-and-bindings.md#a-widget-in-a-widget):
     another widget, drawn in a scope inside the one that holds it, its parameters what the
     component's bindings give there. In Edit mode it's one component, selected whole, its insides
     inert. One that holds itself (an unsaved loop, or one imported) is named rather than drawn
     again. -->
<script lang="ts">

    import { findLayout, layouts, loadLayouts, type LayoutComponent, type WidgetInstance } from './layouts.svelte.ts';
    import { nestedNote } from './nesting.ts';
    import WidgetView from './WidgetView.svelte';

    interface Props {
        inst: WidgetInstance;
        c:    LayoutComponent;
        edit: boolean;
    }

    let { inst, c, edit }: Props = $props();

    if (!layouts.loaded) void loadLayouts();

    // Made again only for another instance holding it, so its sources run once when it's shown.
    const child = $derived(inst.inner(() => c, () => findLayout(c.widget)));

    const why = $derived(nestedNote(inst, c, edit));

</script>

{#if !c.widget && !edit}
    <!-- Nothing chosen: nothing shown, outside Edit mode. -->
{:else if why}
    <div class="nw-note">{why}</div>
{:else}
    <WidgetView inst={child} />
{/if}

<style>

    .nw-note {
        padding:       var(--space-2xs) var(--space-xs);
        border:        var(--border-width-sm) dashed var(--colour-border-default);
        border-radius: var(--radius-sm);
        color:         var(--colour-text-tertiary);
        font-size:     var(--font-size-xs);
    }

</style>
