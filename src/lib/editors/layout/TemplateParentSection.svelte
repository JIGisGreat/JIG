<!-- The Layout tab's Drawn In, for a Web Template
     (docs/library/sites/building-a-site.md#templates-in-templates): the template it's drawn in, its
     parent, whose slots its own components fill as a Page's do, or None, drawn alone. A template
     drawn in this one, however far in, isn't offered: it would draw this one in itself, which the
     engine refuses, and nor is one with no slot, which nothing could be drawn in (marked, and
     refused by the engine too). Open shows the parent here (Back returns). Each change is an undo
     step. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Select from '#lib/components/Select.svelte';
    import { findLayout, layouts, showLayout, updateLayout, type LayoutInfo } from './layouts.svelte.ts';
    import { slotsIn } from './slots.ts';
    import { chainOf, wouldLoop } from './template-chain.ts';

    interface Props {
        widget: LayoutInfo;
    }

    let { widget }: Props = $props();

    // The saved layouts, this one as it's being edited.
    const get = (k: string) => (k === widget.key ? widget : findLayout(k));
    const options = $derived([
        { value: '', label: t('None') },
        ...layouts.list.filter((l) => l.type === 'web_template' && l.key !== widget.key).map((l) => {
            const loops = wouldLoop(widget.key, l.key, get);
            const bare = !loops && l.key !== widget.template && !slotsIn(l.components).length;
            return {
                value: l.key,
                label: loops ? t('{name} (drawn in this one)', { name: l.name }) : bare ? t('{name} (has no slot)', { name: l.name }) : l.name,
                disabled: loops || bare
            };
        }),
        ...(widget.template && !layouts.list.some((l) => l.key === widget.template && l.type === 'web_template') ? [{ value: widget.template, label: t('Missing') }] : [])
    ]);
    /** The templates around it, outermost last, for the line under the picker. */
    const around = $derived(chainOf(widget.template, get).filter((x) => x.key !== widget.key));

</script>

<div class="tp-section">{t('Drawn In')}</div>
<div class="tp-row">
    <Select compact label={t('Drawn In')} {options} value={widget.template ?? ''} tooltip={tip('The web template this one is drawn in, its own components in that one’s slots, as a page’s are: a site template with the header and footer, say')}
        onchange={(o) => o && o.value !== (widget.template ?? '') && void updateLayout(widget, { template: o.value || null }, t('Change Drawn In'))} />
    <Button size="sm" variant="ghost" icon="lucide:external-link" aria_label={t('Open')} tooltip={tip('Open the template it’s drawn in here; Back returns')} disabled={!around.length} onclick={() => around[0] && void showLayout(around[0].key)} />
</div>
<div class="tp-muted">
    {#if around.length > 1}
        <span translate="no">{around.map((x) => x.name ?? '').join(' › ')}</span>
    {:else if !around.length}
        {t('None: drawn alone. Pages and posts drawn in it fill its slots.')}
    {:else}
        {t('Its own components fill the slots of the template it’s drawn in: each names its slot in its Component tab, and one naming none fills Content.')}
    {/if}
</div>

<style>

    .tp-section {
        margin-top:  var(--space-xs);
        color:       var(--colour-text-secondary);
        font-weight: var(--font-weight-semibold);
    }

    .tp-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .tp-row > :global(:first-child) { flex: 1; min-width: 0; }

    .tp-muted { color: var(--colour-text-tertiary); }

</style>
