<!-- The Docs editor's page (docs/editors/docs.md#the-docs-editor): its Markdown, its links between
     pages followed in place and the rest opened in a new tab or left as words, scrolled to the
     area's heading as it's shown, and the heading in view kept as the area's place while it's
     read. -->
<script lang="ts">

    import { tick } from 'svelte';
    import Markdown from '#lib/components/Markdown.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { docs, docsSpace, go, placeOf, readDoc, type DocText } from './docs.svelte.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        area: AreaLeaf;
        /** The page shown, once it's read. */
        shown?: DocText | null;
    }

    let { area, shown = $bindable(null) }: Props = $props();

    // svelte-ignore state_referenced_locally
    const s = docsSpace(area);

    let scroller = $state<HTMLDivElement>();
    let missing = $state(false);

    $effect(() => {
        const path = s.page;
        void docs.read;
        missing = false;
        void readDoc(path).then((p) => {
            if (s.page !== path) return;
            shown = p;
            missing = !p;
        });
    });

    /** The place the reader scrolled to, written as the area's: not one to scroll to. */
    let followed = { page: '', at: '' };

    /** Room above a heading gone to, as the CSS's `scroll-margin-top`. */
    const MARGIN = () => parseFloat(getComputedStyle(document.documentElement).fontSize);

    const headingAt = (at: string) => scroller?.querySelector<HTMLElement>(`[data-anchor="${CSS.escape(at)}"]`);

    // Scroll to the area's place as a page is shown or a link, Back or the sidebar goes to one.
    $effect(() => {
        const page = shown?.page;
        const at = s.at;
        if (!page || page !== s.page || (followed.page === page && followed.at === at)) return;
        followed = { page, at };
        void tick().then(() => {
            if (!scroller) return;
            const el = at ? headingAt(at) : null;
            // Its own scrolling only: scrollIntoView would scroll the area's frame too.
            scroller.scrollTop = el ? scroller.scrollTop + el.getBoundingClientRect().top - scroller.getBoundingClientRect().top - MARGIN() : 0;
        });
    });

    let frame = 0;

    /** The last heading above the top quarter of the view: the one being read. */
    function track() {
        if (frame) return;
        frame = requestAnimationFrame(() => {
            frame = 0;
            if (!scroller || !shown || shown.page !== s.page) return;
            const line = scroller.getBoundingClientRect().top + scroller.clientHeight / 4;
            let at = '';
            for (const h of scroller.querySelectorAll<HTMLElement>('[data-anchor]')) {
                if (h.getBoundingClientRect().top > line) break;
                at = h.dataset.anchor ?? '';
            }
            if (at === s.at) return;
            followed = { page: s.page, at };
            s.at = at;
        });
    }

    $effect(() => () => cancelAnimationFrame(frame));

    function follow(href: string) {
        const to = placeOf(href);
        if (to) go(s, to);
    }

</script>

<div class="dp nowheel" bind:this={scroller} onscroll={track}>
    {#if shown && shown.page === s.page}
        <div class="dp-page" translate="no">
            <Markdown source={shown.text} breaks={false} anchors follows={(href) => !!placeOf(href)} onfollow={follow} />
        </div>
    {:else if missing}
        <div class="dp-empty">
            <Icon icon="lucide:file-question" size="2rem" colour="var(--colour-text-tertiary)" />
            <div>{t('No page {page} in JIG’s docs.', { page: s.page })}</div>
        </div>
    {:else}
        <div class="dp-empty">{t('Loading…')}</div>
    {/if}
</div>

<style>

    .dp {
        flex:       1;
        min-width:  0;
        overflow-y: auto;
        padding:    var(--space-lg) var(--space-xl);
    }

    /* A line as long as reads well, as the Blender Manual's. */
    .dp-page {
        max-width: 48rem;
        margin:    0 auto;
        padding-block-end: 40vh;
    }

    .dp-page :global(h2) {
        margin-top:     var(--space-lg);
        padding-bottom: var(--space-2xs);
        border-bottom:  var(--border-width-sm) solid var(--colour-border-default);
    }

    .dp-empty {
        display:         flex;
        flex-direction:  column;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-sm);
        height:          100%;
        color:           var(--colour-text-secondary);
        font-size:       var(--font-size-xs);
    }

</style>
