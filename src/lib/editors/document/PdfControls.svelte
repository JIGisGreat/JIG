<!-- A PDF's controls (docs/editors/document-viewer.md#pdfs), in a Document Viewer's header and on
     its Full Screen's bar: the page being read, which takes one to go to, and how many; the zoom;
     and Find, with how many it found and the next and last. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import MenuButton, { type MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import SearchInput from '#lib/components/SearchInput.svelte';
    import Spinner from '#lib/components/Spinner.svelte';
    import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { ZOOMS, type PdfViewer } from './pdf-viewer.svelte.ts';

    interface Props {
        v: PdfViewer;
    }

    let { v }: Props = $props();

    const percent = (z: number) => `${Math.round(z * 100).toLocaleString(locale())}%`;

    const zoomItems = (): MenuButtonItem[] => [
        { id: 'auto', label: t('Automatic'), checked: v.fit === 'auto', onclick: () => v.fitTo('auto') },
        { id: 'width', label: t('Fit Width'), checked: v.fit === 'width', onclick: () => v.fitTo('width') },
        { id: 'page', label: t('Fit Page'), checked: v.fit === 'page', onclick: () => v.fitTo('page') },
        ...ZOOMS.map((z, i) => ({ id: String(z), label: percent(z), separator: i === 0, checked: !v.fit && Math.abs(v.zoom - z) < 0.001, onclick: () => void v.zoomTo(z) }))
    ];

    // Enter in Find goes to the next found, Shift+Enter the one before, once what's typed has
    // been searched for; the field keeps its keys from the window, so it's taken here first.
    function enter(e: KeyboardEvent) {
        const field = e.target;
        if (e.key !== 'Enter' || !(field instanceof HTMLInputElement) || field.value !== v.query || !v.hits.length) return;
        e.preventDefault();
        e.stopPropagation();
        v.go(v.current + (e.shiftKey ? -1 : 1));
    }

</script>

{#if v.doc}
    <div class="pc-group">
        <div class="pc-page">
            <NumberField compact integer aria_label={t('Page')} min={1} max={v.sizes.length} value={v.page} onchange={(n) => v.goToPage(n)} />
        </div>
        <div class="pc-muted">{t('of {n}', { n: v.sizes.length.toLocaleString(locale()) })}</div>
    </div>
    <div class="pc-group">
        <Button compact variant="ghost" size="sm" icon="lucide:zoom-out" tooltip={tip('Zoom Out')} onclick={() => void v.zoomTo(v.stepped(-1))} />
        <MenuButton compact label={percent(v.zoom)} tooltip={tip('Zoom')} items={zoomItems} />
        <Button compact variant="ghost" size="sm" icon="lucide:zoom-in" tooltip={tip('Zoom In')} onclick={() => void v.zoomTo(v.stepped(1))} />
    </div>
    <div class="pc-group" bind:this={v.search} onkeydowncapture={enter} role="search">
        <SearchInput compact settle={250} placeholder={t('Find in PDF')} aria_label={t('Find in PDF')} value={v.query} onsearch={(q) => void v.find(q)} />
        {#if v.query.trim()}
            <div class="pc-muted pc-count">
                {#if v.hits.length}
                    {t('{n} of {count}', { n: (v.current + 1).toLocaleString(locale()), count: v.hits.length.toLocaleString(locale()) })}
                {:else if !v.searching}
                    {t('Not found')}
                {/if}
            </div>
            {#if v.searching}<Spinner size="var(--space-md)" />{/if}
        {/if}
        <Button compact variant="ghost" size="sm" icon="lucide:chevron-up" tooltip={tip('Previous')} disabled={!v.hits.length} onclick={() => v.go(v.current - 1)} />
        <Button compact variant="ghost" size="sm" icon="lucide:chevron-down" tooltip={tip('Next')} disabled={!v.hits.length} onclick={() => v.go(v.current + 1)} />
    </div>
{/if}

<style>

    .pc-group {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
        flex-shrink: 0;
    }

    .pc-page { inline-size: 4.5rem; }

    .pc-count { white-space: nowrap; }

    .pc-muted { color: var(--colour-text-tertiary); }

</style>
