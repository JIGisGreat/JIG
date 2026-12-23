<!-- A PDF's pages (docs/editors/document-viewer.md#pdfs), in a Document Viewer or its Full Screen:
     scrolled one under another, only those near the view drawn (`PdfPage.svelte`), Ctrl+wheel
     zooming; or the password it asks for, why it can't be shown, or a spinner while it opens. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import PasswordInput from '#lib/components/PasswordInput.svelte';
    import Spinner from '#lib/components/Spinner.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import PdfPage from './PdfPage.svelte';
    import type { PdfViewer } from './pdf-viewer.svelte.ts';

    interface Props {
        v:      PdfViewer;
        name:   string;
        /** Take the keys as the pages open, so the arrows and Page Down scroll them. */
        focus?: boolean;
    }

    let { v, name, focus = false }: Props = $props();

    let password = $state('');

    // The page it opened at, once the pages are there to scroll to: before the fit below, which
    // keeps the page being read where it is as it zooms.
    $effect(() => {
        if (v.doc && v.scroller && v.view.height) untrack(() => v.started());
    });

    // The fit followed as the view's size changes, and set once the first page's size is known.
    $effect(() => {
        const fit = v.fit;
        if (!v.doc || !fit) return;
        void v.view.width;
        void v.view.height;
        void v.sizes;
        untrack(() => Math.abs(v.fitted(fit) - v.zoom) > 0.001 && void v.zoomTo(v.fitted(fit), fit));
    });

    // The page a hit moved to is brought near, so it's drawn and scrolls the hit into view.
    $effect(() => {
        if (v.reveal === 0) return;
        const hit = v.hits[v.current];
        if (hit && !untrack(() => v.near.includes(hit.page))) untrack(() => v.goToPage(hit.page));
    });

    $effect(() => {
        if (focus && v.doc && v.scroller) v.scroller.focus({ preventScroll: true });
    });

    // Scrolling and Ctrl+wheel heard for the viewer shown, and no longer once it's gone: Full
    // Screen's pages scroll as they fade out, after they've been destroyed, and read the viewer
    // then warned `derived_inert` (HtmlPages.svelte does the same).
    $effect(() => {
        const viewer = v, s = v.scroller;
        if (!s) return;
        const scroll = () => {
            viewer.top = s.scrollTop;
        };
        const wheel = (e: WheelEvent) => {
            if (!(e.ctrlKey || e.metaKey)) return;
            e.preventDefault();
            void viewer.zoomTo(viewer.stepped(e.deltaY < 0 ? 1 : -1));
        };
        s.addEventListener('scroll', scroll, { passive: true });
        s.addEventListener('wheel', wheel, { passive: false });
        return () => {
            s.removeEventListener('scroll', scroll);
            s.removeEventListener('wheel', wheel);
        };
    });

    function answer(e: SubmitEvent) {
        e.preventDefault();
        v.answer(password);
    }

</script>

{#if v.doc}
    <div
        class="pg"
        bind:this={v.scroller}
        bind:clientWidth={v.view.width}
        bind:clientHeight={v.view.height}
        tabindex="-1"
        role="document"
        aria-label={name}
    >
        <div class="pg-pages" style:block-size="{v.offsets.at(-1)}px" style:min-inline-size="{v.width}px">
            {#each v.near as n (n)}
                <PdfPage {v} number={n} />
            {/each}
        </div>
    </div>
{:else if v.asking}
    <form class="pg-centre pg-ask" onsubmit={answer}>
        <Icon icon="lucide:lock" size="1.5rem" />
        <div>{v.asking.wrong ? t('The password is wrong.') : t('{name} needs a password.', { name })}</div>
        <PasswordInput compact aria_label={t('Password')} bind:value={password} />
        <Button type="submit" size="sm" disabled={!password}>{t('Open')}</Button>
    </form>
{:else if v.error}
    <div class="pg-centre">
        <Icon icon="lucide:file-x" size="1.5rem" />
        <div>{t("{name} can't be shown.", { name })}</div>
        <div class="pg-muted" translate="no">{v.error}</div>
    </div>
{:else}
    <div class="pg-centre"><Spinner /></div>
{/if}

<style>

    .pg {
        position:   relative;
        flex:       1;
        min-height: 0;
        overflow:   auto;
        outline:    none;
        background: var(--colour-bg-subtle);
    }

    .pg-pages {
        position: relative;
    }

    .pg-centre {
        flex:            1;
        display:         flex;
        flex-direction:  column;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-sm);
        padding:         var(--space-xl);
        text-align:      center;
    }

    .pg-ask {
        align-self:  center;
        inline-size: min(20rem, 100%);
    }

    .pg-muted { color: var(--colour-text-tertiary); }

</style>
