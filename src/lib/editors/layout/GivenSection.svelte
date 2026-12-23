<!-- A Web Template's Layout tab's What It's Given
     (docs/library/sites/building-a-site.md#what-a-web-template-is-given): each value a post's or a
     tag's template is given by a parameter of its name (../sites/site-words.ts), with Add a
     Component Bound to It, which makes the parameter if there's none and adds the component that
     shows it best, bound to it: one undo step. A post's Body goes in its Content slot too. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import { GIVEN, givenTo, type Given } from '#lib/editors/sites/site-words.ts';
    import { describe } from './components.ts';
    import { addBound, type LayoutInfo } from './layouts.svelte.ts';
    import { SLOT } from './slots.ts';

    interface Props {
        widget: LayoutInfo;
    }

    let { widget }: Props = $props();

    const plainName = (x: string) => x.replace(/[\s_-]+/g, '').toLowerCase();
    const has = (g: Given) => widget.parameters.some((p) => plainName(p.name) === plainName(g.name));
    const slotted = $derived(widget.components.some((c) => c.type === SLOT));

    const add = (g: Given) => addBound(widget, g.name, g.type, g.component, g.prop, g.fields, g.also);

</script>

<div class="gv-section">{t('What It’s Given')}</div>
<div class="gv-muted">{slotted ? t('A post’s Body goes into its Content slot. Each of these is given to a parameter of its name:') : t('Each of these is given to a parameter of its name; a Slot named Content takes a post’s Body too:')}</div>
<div class="gv-list">
    {#each GIVEN as g (g.name)}
        <div class="gv-row">
            <span class="gv-name" translate="no">{g.name}</span>
            <span class="gv-to">{givenTo(g)}</span>
            {#if has(g)}<span role="img" aria-label={t('Has a parameter of this name')} data-tooltip={tip('Has a parameter of this name')}><Icon icon="lucide:check" size="0.8rem" colour="var(--colour-text-tertiary)" /></span>{/if}
            <Button size="xs" compact variant="ghost" icon="lucide:plus" aria_label={t('Add a component bound to {name}', { name: g.name })}
                tooltip={tip('Add a {component} bound to it, and its parameter if there’s none', { component: describe(g.component).label })} onclick={() => void add(g)} />
        </div>
    {/each}
</div>

<style>

    .gv-section {
        margin-top:  var(--space-xs);
        color:       var(--colour-text-secondary);
        font-weight: var(--font-weight-semibold);
    }

    .gv-muted { color: var(--colour-text-tertiary); }

    .gv-list {
        display:        flex;
        flex-direction: column;
    }

    .gv-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        min-height:  var(--control-compact-height, 1.5rem);
    }

    .gv-name { font-weight: var(--font-weight-medium); }

    .gv-to {
        flex:  1;
        color: var(--colour-text-tertiary);
    }

</style>
