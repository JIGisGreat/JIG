<!-- A page's zoom buttons at the lower left of the Layout Editor's canvas
     (docs/editors/layout-editor/pages.md#placing-on-a-page), a sized page's and a flowing one's:
     Zoom In, Zoom Out and Fit, drawn as the other canvases' (`view-panel` and `view-button`,
     styles/components/view-chrome.css). -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { MAX_ZOOM, MIN_ZOOM } from './flow-view.ts';

    interface Props {
        zoom:  number;
        /** What Fit fits: a sized page in the view, or a flowing one's width. */
        fit:   string;
        onin:  () => void;
        onout: () => void;
        onfit: () => void;
    }

    let { zoom, fit, onin, onout, onfit }: Props = $props();

</script>

<div class="zb view-panel win-chrome" role="toolbar" aria-label={t('Page view controls')} aria-orientation="vertical">
    <!-- Svelte Flow's icons (MIT), as the other canvases' buttons. -->
    <button class="view-button" aria-label={t('Zoom In')} data-tooltip={tip('Zoom In (+)')} disabled={zoom >= MAX_ZOOM} onclick={onin}>
        <svg viewBox="0 0 32 32" aria-hidden="true"><path d="M32 18.133H18.133V32h-4.266V18.133H0v-4.266h13.867V0h4.266v13.867H32z" /></svg>
    </button>
    <button class="view-button" aria-label={t('Zoom Out')} data-tooltip={tip('Zoom Out (−)')} disabled={zoom <= MIN_ZOOM} onclick={onout}>
        <svg viewBox="0 0 32 5" aria-hidden="true"><path d="M0 0h32v4.2H0z" /></svg>
    </button>
    <button class="view-button" aria-label={t('Fit Page')} data-tooltip={fit} onclick={onfit}>
        <svg viewBox="0 0 32 30" aria-hidden="true"><path d="M3.692 4.63c0-.53.4-.938.939-.938h5.215V0H4.708C2.13 0 0 2.054 0 4.63v5.216h3.692V4.631zM27.354 0h-5.2v3.692h5.17c.53 0 .984.4.984.939v5.215H32V4.631A4.624 4.624 0 0027.354 0zm.954 24.83c0 .532-.4.94-.939.94h-5.215v3.768h5.215c2.577 0 4.631-2.13 4.631-4.707v-5.139h-3.692v5.139zm-23.677.94c-.531 0-.939-.4-.939-.94v-5.138H0v5.139c0 2.577 2.13 4.707 4.708 4.707h5.138V25.77H4.631z" /></svg>
    </button>
</div>

<style>

    .zb {
        position:           absolute;
        inset-block-end:    var(--space-md);
        inset-inline-start: var(--space-md);
        z-index:            var(--z-raised);
        display:            flex;
        flex-direction:     column;
    }

</style>
