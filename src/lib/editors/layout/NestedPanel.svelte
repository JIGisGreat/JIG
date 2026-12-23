<!-- The Component tab's own part for a Widget or Repeat component
     (docs/editors/layout-editor/interface-and-bindings.md#a-widget-in-a-widget): which widget it
     shows, with Open, and a binding for each of that widget's parameters, to a value or to what the
     widget holding it has (its parameters, data outputs or controls), as a property is bound. In a
     Page, each widget offered says what of it does nothing once published (./page-marks.ts). -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Select from '#lib/components/Select.svelte';
    import BindingField from './BindingField.svelte';
    import { everyComponent, findLayout, setNested, setParam, showLayout, type LayoutComponent, type LayoutInfo } from './layouts.svelte.ts';
    import { nestable } from './nesting.ts';
    import { onPage, widgetMark } from './page-marks.ts';

    interface Props {
        widget: LayoutInfo;
        c:      LayoutComponent;
        /** Inside a Repeat that repeats its own components: a parameter can take the item's fields. */
        item?:  boolean;
    }

    let { widget, c, item = false }: Props = $props();

    const shown = $derived(findLayout(c.widget));
    /** A Repeat showing another widget keeps the components inside it, drawn again once it repeats them. */
    const kept = $derived(c.type === 'repeat' && c.widget ? everyComponent(widget).filter((x) => x.parent === c.id).length : 0);
    const options = $derived([
        // A Repeat may repeat the components inside it instead
        // (docs/editors/layout-editor/interface-and-bindings.md#one-for-each-item).
        ...(c.type === 'repeat' ? [{ value: '', label: t('Its Own Components'), description: tip('The components inside it, for each item') }] : []),
        ...nestable(widget).map((w) => ({ value: w.key, label: w.name, description: (onPage(widget) && widgetMark(w.key)) || undefined })),
        // One that's there already stays named, even if it couldn't be chosen now.
        ...(c.widget && !nestable(widget).some((w) => w.key === c.widget) ? [{ value: c.widget, label: shown?.name ?? t('Missing widget') }] : [])
    ]);

</script>

<div class="np">
    <div class="np-row">
        <div class="np-pick">
            <Select compact label={t('Widget')} {options} value={c.widget ?? ''} placeholder={t('Choose…')} onchange={(o) => o && o.value !== (c.widget ?? '') && void setNested(widget, c.id, o.value)} />
        </div>
        <Button size="xs" compact variant="ghost" icon="lucide:external-link" aria_label={t('Open in Layout Editor')} tooltip={tip('Open in Layout Editor')} disabled={!shown} onclick={() => c.widget && void showLayout(c.widget)} />
    </div>
    {#if kept}
        <div class="np-muted">{t(['The component inside isn’t drawn while it repeats a widget: choose Its Own Components to draw it again.', 'The {n} components inside aren’t drawn while it repeats a widget: choose Its Own Components to draw them again.'], { n: kept })}</div>
    {/if}
    {#if shown?.parameters.length}
        <div class="np-section">{t('Parameters')}</div>
        {#if c.type === 'repeat'}
            <div class="np-muted">{t('Each item’s fields set the parameters of the same name; bind here what an item doesn’t have.')}</div>
        {/if}
        {#each shown.parameters as p (p.id)}
            <BindingField
                {widget}
                id={p.id}
                label={p.name}
                type={p.type}
                binding={c.params?.[p.id]}
                default={p.default}
                fields={p.fields}
                description={p.description || undefined}
                {item}
                onchange={(b) => setParam(widget, c.id, p.id, b, t('Change {property}', { property: p.name }))}
            />
        {/each}
    {:else if shown}
        <div class="np-muted">{t('“{name}” has no parameters to set.', { name: shown.name })}</div>
    {/if}
</div>

<style>

    .np {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .np-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
    }

    .np-pick { flex: 1; min-width: 0; }

    .np-muted { color: var(--colour-text-tertiary); }

    .np-section {
        margin-top:  var(--space-xs);
        color:       var(--colour-text-secondary);
        font-weight: var(--font-weight-semibold);
    }

</style>
