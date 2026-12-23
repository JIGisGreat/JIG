<!-- A Word or LibreOffice document's controls (docs/editors/document-viewer.md#word-and-libreoffice-documents),
     in a Document Viewer's header and on its Full Screen's bar: the text's size, and Find, with
     how many it found and the next and last. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import MenuButton, { type MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import SearchInput from '#lib/components/SearchInput.svelte';
    import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import type { HtmlViewer } from './html-viewer.svelte.ts';
    import { ZOOMS } from './pdf-viewer.svelte.ts';

    interface Props {
        v: HtmlViewer;
    }

    let { v }: Props = $props();

    const percent = (z: number) => `${Math.round(z * 100).toLocaleString(locale())}%`;

    const zoomItems = (): MenuButtonItem[] =>
        ZOOMS.map((z) => ({ id: String(z), label: percent(z), checked: Math.abs(v.zoom - z) < 0.001, onclick: () => v.zoomTo(z) }));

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
    <div class="hc-group">
        <Button compact variant="ghost" size="sm" icon="lucide:zoom-out" tooltip={tip('Zoom Out')} onclick={() => v.zoomTo(v.stepped(-1))} />
        <MenuButton compact label={percent(v.zoom)} tooltip={tip('Zoom')} items={zoomItems} />
        <Button compact variant="ghost" size="sm" icon="lucide:zoom-in" tooltip={tip('Zoom In')} onclick={() => v.zoomTo(v.stepped(1))} />
    </div>
    <div class="hc-group" bind:this={v.search} onkeydowncapture={enter} role="search">
        <SearchInput compact settle={250} placeholder={t('Find in Document')} aria_label={t('Find in Document')} value={v.query} onsearch={(q) => v.find(q)} />
        {#if v.query.trim()}
            <div class="hc-muted hc-count">
                {v.hits.length
                    ? t('{n} of {count}', { n: (v.current + 1).toLocaleString(locale()), count: v.hits.length.toLocaleString(locale()) })
                    : t('Not found')}
            </div>
        {/if}
        <Button compact variant="ghost" size="sm" icon="lucide:chevron-up" tooltip={tip('Previous')} disabled={!v.hits.length} onclick={() => v.go(v.current - 1)} />
        <Button compact variant="ghost" size="sm" icon="lucide:chevron-down" tooltip={tip('Next')} disabled={!v.hits.length} onclick={() => v.go(v.current + 1)} />
    </div>
{/if}

<style>

    .hc-group {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
        flex-shrink: 0;
    }

    .hc-count { white-space: nowrap; }

    .hc-muted { color: var(--colour-text-tertiary); }

</style>
