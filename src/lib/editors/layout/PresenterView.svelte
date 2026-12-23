<!-- The presenter window (docs/editors/layout-editor/pages.md#presenting): the page shown and the
     next, the notes of the one shown, where it's up to and the time since it started, with buttons
     to the page before and after and to stop. It's mounted into a second window by
     ./Present.svelte, its state the presenting window's, so it's given that window (`win`) to
     measure; the pages are drawn still. -->
<script lang="ts">

    import { onMount } from 'svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import { fmt_time } from '#lib/utils/fmt_time.ts';
    import FittedPage from './FittedPage.svelte';
    import type { LayoutInfo, PageSize, WidgetInstance } from './layouts.svelte.ts';

    interface Props {
        win:       Window;
        w:         LayoutInfo;
        size:      PageSize;
        inst:      WidgetInstance;
        templates: Record<string, WidgetInstance>;
        /** The page shown, from 0. */
        at:        number;
        /** When presenting started, in milliseconds. */
        started:   number;
        onturn:    (by: number) => void;
        onstop:    () => void;
    }

    let { win, w, size, inst, templates, at, started, onturn, onstop }: Props = $props();

    let room = $state({ w: 0, h: 0 });
    let now = $state(Date.now());

    onMount(() => {
        const measure = () => (room = { w: win.innerWidth, h: win.innerHeight });
        measure();
        win.addEventListener('resize', measure);
        const tick = win.setInterval(() => (now = Date.now()), 1000);
        return () => {
            win.removeEventListener('resize', measure);
            win.clearInterval(tick);
        };
    });

    const page = $derived(w.pages[at]);
    const next = $derived(w.pages[at + 1]);
    // The page shown takes three fifths of the width, the next the rest, both above the notes.
    const GAP = 32;
    const shownRoom = $derived({ w: Math.max(0, room.w * 0.6 - GAP * 1.5), h: Math.max(0, room.h * 0.55 - GAP * 2) });
    const nextRoom = $derived({ w: Math.max(0, room.w * 0.4 - GAP * 1.5), h: Math.max(0, room.h * 0.4 - GAP * 2) });
    const template = (id: string | null) => (id ? templates[id] : undefined);

</script>

<div class="pv">
    <div class="pv-top">
        <span class="pv-where">{t('Page {n} of {count}', { n: at + 1, count: w.pages.length })}</span>
        <span class="pv-time" data-testid="presenter-time">{fmt_time((now - started) / 1000)}</span>
        <div class="pv-buttons">
            <Button size="sm" variant="ghost" icon="lucide:chevron-left" aria_label={t('Page Before')} disabled={at <= 0} onclick={() => onturn(-1)} />
            <Button size="sm" variant="ghost" icon="lucide:chevron-right" aria_label={t('Page After')} disabled={at >= w.pages.length - 1} onclick={() => onturn(1)} />
            <Button size="sm" variant="outline" icon="lucide:square" onclick={onstop}>{t('Stop Presenting')}</Button>
        </div>
    </div>
    <div class="pv-pages">
        <div class="pv-shown">
            {#if page}
                <FittedPage {inst} {size} {page} template={template(page.template)} number={at + 1} count={w.pages.length} room={shownRoom} still />
            {/if}
        </div>
        <div class="pv-next">
            <span class="pv-label">{t('Next')}</span>
            {#if next}
                <FittedPage {inst} {size} page={next} template={template(next.template)} number={at + 2} count={w.pages.length} room={nextRoom} still />
            {:else}
                <span class="pv-end">{t('The end')}</span>
            {/if}
        </div>
    </div>
    <div class="pv-notes">
        <span class="pv-label">{t('Notes')}</span>
        {#if page?.notes}
            <div class="pv-text" translate="no">{page.notes}</div>
        {:else}
            <div class="pv-none">{t('This page has no notes.')}</div>
        {/if}
    </div>
</div>

<style>

    .pv {
        box-sizing:     border-box;
        display:        flex;
        flex-direction: column;
        gap:            var(--space-md);
        height:         100vh;
        padding:        var(--space-md);
        background:     var(--colour-bg-base);
        color:          var(--colour-text-primary);
        font-family:    var(--font-family-body);
    }

    .pv-top {
        display:     flex;
        align-items: center;
        gap:         var(--space-lg);
        font-size:   var(--font-size-lg);
    }

    .pv-time { font-variant-numeric: tabular-nums; color: var(--colour-text-secondary); }

    .pv-buttons {
        display:            flex;
        gap:                var(--space-xs);
        margin-inline-start: auto;
    }

    .pv-pages {
        display: flex;
        gap:     var(--space-xl);
    }

    .pv-shown { flex: 3; display: flex; justify-content: center; }

    .pv-next {
        flex:           2;
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-xs);
    }

    .pv-label {
        align-self: start;
        color:      var(--colour-text-secondary);
        font-size:  var(--font-size-sm);
    }

    .pv-end, .pv-none { color: var(--colour-text-secondary); }

    .pv-notes {
        flex:           1;
        min-height:     0;
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        overflow:       auto;
    }

    .pv-text {
        white-space: pre-wrap;
        font-size:   var(--font-size-xl);
        line-height: 1.5;
    }

</style>
