<!-- The Docs tab of every editor's sidebar (docs/editors/docs.md#the-docs-tab): the editor's own
     document, as `editors.ts` names it, from the heading it starts at when it shares a page.
     Links within the page go there in the tab; links to other pages, and Open in Docs Editor,
     show them in a Docs editor, the latter at the heading being read. -->
<script lang="ts">

    import { tick } from 'svelte';

    import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Markdown from '#lib/components/Markdown.svelte';
    import { EDITORS } from '#lib/app/editors.ts';
    import { sidebarBody } from '#lib/app/sidebar-body.ts';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { docs, loadMap, placeOf, readDoc, showDoc, type DocText } from './docs.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    const ref = $derived(EDITORS[area.type].doc);
    const page = $derived(ref.split('#')[0]);
    const start = $derived(ref.split('#')[1] ?? '');

    let shown = $state<DocText | null>(null);
    let missing = $state(false);
    let root = $state<HTMLDivElement>();

    void loadMap();

    $effect(() => {
        const path = page;
        void docs.read;
        missing = false;
        void readDoc(path).then((p) => {
            if (page !== path) return;
            shown = p;
            missing = !p;
        });
    });

    /** The sidebar's body, which scrolls the tab. */
    const box = sidebarBody();

    /** Scroll the tab to a heading, the top for none: its own scrolling, as `scrollIntoView`
        would scroll the area's frame too. */
    function scrollTo(at: string) {
        const b = box();
        if (!b) return;
        const el = at ? root?.querySelector<HTMLElement>(`[data-anchor="${CSS.escape(at)}"]`) : null;
        b.scrollTop = el ? b.scrollTop + el.getBoundingClientRect().top - b.getBoundingClientRect().top - (root?.querySelector('.dt-bar')?.clientHeight ?? 0) : 0;
    }

    // At the editor's heading once the page is drawn.
    $effect(() => {
        if (!shown || shown.page !== page) return;
        const at = start;
        void tick().then(() => scrollTo(at));
    });

    /** The last heading above the top of the tab's view: the one being read. */
    function reading(): string {
        const b = box();
        if (!b || !root) return start;
        const line = b.getBoundingClientRect().top + (root.querySelector('.dt-bar')?.clientHeight ?? 0) + 4;
        let at = '';
        for (const h of root.querySelectorAll<HTMLElement>('[data-anchor]')) {
            if (h.getBoundingClientRect().top > line) break;
            at = h.dataset.anchor ?? '';
        }
        return at;
    }

    function follow(href: string) {
        const to = placeOf(href);
        if (!to) return;
        if (to.page === page) scrollTo(to.at);
        else void showDoc(href);
    }

    function open() {
        const at = reading();
        void showDoc(at ? `${page}#${at}` : page);
    }

</script>

<div class="dt" bind:this={root}>
    <!-- A wall display has no Docs editor to open it in (docs/editors/dashboard/wall-display.md).
         -->
    {#if !onWall()}
        <div class="dt-bar">
            <Button size="sm" variant="outline" icon="lucide:book-open" tooltip={tip('Show this in a Docs editor, at the heading being read')} onclick={open}>{t('Open in Docs Editor')}</Button>
        </div>
    {/if}
    {#if shown && shown.page === page}
        <div class="dt-page" translate="no">
            <Markdown source={shown.text} compact breaks={false} anchors follows={(href) => !!placeOf(href)} onfollow={follow} />
        </div>
    {:else if missing}
        <div class="esb-empty">{t('No page {page} in JIG’s docs.', { page })}</div>
    {:else if docs.failed}
        <div class="esb-empty">{t('Couldn’t read the docs: {error}', { error: docs.failed })}</div>
    {:else}
        <div class="esb-empty">{t('Loading…')}</div>
    {/if}
</div>

<style>

    .dt {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        min-width:      0;
    }

    /* Kept in sight as the page scrolls under it. */
    .dt-bar {
        position:       sticky;
        top:            calc(-1 * var(--esb-pad, 0rem));
        z-index:        var(--z-raised);
        margin-block:   calc(-1 * var(--esb-pad, 0rem)) 0;
        padding-block:  var(--esb-pad, 0rem) var(--space-xs);
        background:     var(--colour-bg-surface);
    }

    /* The page's room at its end, so its last heading can come to the top. */
    .dt-page { padding-block-end: 50vh; }

    /* A wide table scrolls on its own rather than the sidebar. */
    .dt-page :global(table) {
        display:    block;
        overflow-x: auto;
    }

</style>
