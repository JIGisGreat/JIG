<!-- The Layout tab's Page, for a Layout's page shown
     (docs/editors/layout-editor/pages.md#the-page-strip): the Document Template it's based on, with
     Open, which shows the template here (Back returns), and its notes, the speaker's, each change
     an undo step (notes once typing settles). -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import { setPage } from './page-edits.ts';
    import { findLayout, layouts, showLayout, type LayoutInfo } from './layouts.svelte.ts';

    interface Props {
        /** The Layout, its page shown `onPage`. */
        widget: LayoutInfo;
    }

    let { widget }: Props = $props();

    const at = $derived(widget.pages.findIndex((p) => p.id === widget.onPage));
    const page = $derived(widget.pages[at]);

    const options = $derived([
        { value: '', label: t('None') },
        ...layouts.list.filter((l) => l.type === 'page_template').map((l) => ({ value: l.key, label: l.name })),
        // One deleted, or made another type, keeps its place in the list until it's changed.
        ...(page?.template && !layouts.list.some((l) => l.key === page.template && l.type === 'page_template') ? [{ value: page.template, label: t('Missing') }] : [])
    ]);

</script>

{#if page}
    <div class="pg-section">{t('Page {n}', { n: at + 1 })}</div>
    <div class="pg-row">
        <Select compact label={t('Template')} {options} value={page.template ?? ''} onchange={(o) => o && setPage(widget, page.id, { template: o.value || null })} />
        <Button size="sm" variant="ghost" icon="lucide:external-link" aria_label={t('Open')} tooltip={tip('Open its Document Template here')} disabled={!page.template || !findLayout(page.template)} onclick={() => page.template && void showLayout(page.template)} />
    </div>
    {#key page.id}
        <TextArea
            compact
            label={t('Notes')}
            rows={4}
            placeholder={t('What to say while it’s shown')}
            value={page.notes}
            oninput={(e) => setPage(widget, page.id, { notes: (e.currentTarget as HTMLTextAreaElement).value }, true)}
            onkeydown={(e) => e.stopPropagation()}
        />
    {/key}
{/if}

<style>

    .pg-section {
        margin-top:  var(--space-xs);
        color:       var(--colour-text-secondary);
        font-weight: var(--font-weight-semibold);
    }

    .pg-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .pg-row > :global(:first-child) { flex: 1; min-width: 0; }

</style>
