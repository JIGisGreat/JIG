<!-- The Automations editor's Runs, under the table: the selected automation's recent runs, when
     each was, what started it, and how it went. On a phone, part of the automation's page. -->
<script lang="ts">
    import { errorText } from '#lib/app/errors.ts';

    import { t } from '#lib/i18n/i18n.svelte.ts';

    import { keptPx, scaledPx } from '#lib/app/interface.svelte.ts';
    import { drawnScale } from '#lib/utils/drawn_scale.ts';
    import Icon from '#lib/components/Icon.svelte';
    import { duration, exact, when } from '#lib/app/when.ts';
    import { RUN_STATUS, type Automation } from './automations.svelte.ts';

    interface Props {
        automation: Automation | undefined;
        /** On a phone's page: as tall as it is, and Run Now isn't a right-click. */
        page?:      boolean;
        /** Its height, as dragged (kept pixels), and what to do with a new one. Unset: as tall as its runs, up to 40%. */
        height?:    number;
        onheight?:  (px: number) => void;
    }

    let { automation: selected, page = false, height, onheight }: Props = $props();

    let box = $state<HTMLDivElement>();
    let drag: { y: number; h: number; max: number; s: number } | null = null;

    function down(e: PointerEvent) {
        if (e.button !== 0 || !box) return;
        e.preventDefault();
        (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
        drag = { y: e.clientY, h: box.offsetHeight, max: (box.parentElement?.offsetHeight ?? 600) * 0.85, s: drawnScale(box) };
    }

    function move(e: PointerEvent) {
        if (!drag) return;
        onheight?.(keptPx(Math.min(drag.max, Math.max(48, drag.h + (drag.y - e.clientY) / drag.s))));
    }

    const TRIGGERS: Record<string, string> = $derived({ manual: t('Run Now'), schedule: t('Schedule'), startup: t('Start-up'), calendar_event: t('Calendar event'), mail_received: t('Mail received'), file_changed: t('File changed'), form_submitted: t('Form submitted') });

</script>

<div class="ae-history" class:is-page={page} class:is-sized={height !== undefined} style:height={height === undefined ? undefined : `${scaledPx(height)}px`} bind:this={box}>
    {#if onheight}
        <div class="ae-edge" role="separator" aria-orientation="horizontal" aria-label={t('Height of the runs')} onpointerdown={down} onpointermove={move} onpointerup={() => (drag = null)} onpointercancel={() => (drag = null)}></div>
    {/if}
    <div class="ae-history-head">{selected ? t('Runs of “{name}”', { name: selected.name }) : t('Runs')}</div>
    {#if !selected}
        <div class="ae-hint">{t('Select an automation to see its recent runs.')}</div>
    {:else}
        {#each selected.history as h, i (h.run ?? `${h.at}-${i}`)}
            {@const s = RUN_STATUS[h.status]}
            <div class="ae-run">
                <div class="ae-status ae-tone-{s.tone}" role="img" aria-label={s.label} data-tooltip={s.label}><Icon icon={s.icon} size="0.9em" colour="currentColor" /></div>
                <div class="ae-run-time" data-tooltip={exact(h.at)}>{when(h.at)}</div>
                <div class="ae-dim">{TRIGGERS[h.trigger ?? ''] ?? h.trigger ?? ''}</div>
                <div class="ae-run-detail" data-tooltip={errorText(h) || s.label}>{errorText(h) || (h.status === 'succeeded' ? duration(h.duration_ms) : s.label)}</div>
            </div>
        {:else}
            <div class="ae-hint">{page ? t("It hasn't run yet. Run Now tries it.") : t("It hasn't run yet. Run Now (right-click) tries it.")}</div>
        {/each}
    {/if}
</div>

<style>

    .ae-history {
        flex-shrink:    0;
        max-height:     40%;
        overflow-y:     auto;
        padding:        var(--space-xs) var(--space-sm);
        border-top:     var(--border-width-sm) solid var(--colour-border-default);
        font-size:      var(--font-size-xs);
        position:       relative;
    }

    .ae-history.is-sized { max-height: 85%; }

    .ae-edge {
        position: absolute;
        inset-inline: 0;
        top:      -3px;
        height:   6px;
        z-index:  var(--z-raised);
        cursor:   ns-resize;
    }

    .ae-edge:hover { background: color-mix(in srgb, var(--colour-primary) 35%, transparent); }

    .ae-history.is-page {
        max-height: none;
        padding:    var(--space-sm) 0 0;
        font-size:  var(--font-size-sm);
    }

    .ae-history.is-page .ae-run { grid-template-columns: 1.25rem auto minmax(0, 6rem) minmax(0, 1fr); padding-block: var(--space-2xs); }

    .ae-history-head {
        padding-bottom: var(--space-2xs);
        color:          var(--colour-text-secondary);
        font-weight:    var(--font-weight-semibold);
    }

    .ae-run {
        display:               grid;
        grid-template-columns: 1.25rem 9rem 5.5rem 1fr;
        align-items:           center;
        gap:                   var(--space-xs);
        padding-block:         2px;
    }

    .ae-run-time { color: var(--colour-text-primary); white-space: nowrap; }

    .ae-run-detail {
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
        color:         var(--colour-text-secondary);
    }

    .ae-dim {
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
        color:         var(--colour-text-secondary);
    }

    .ae-status {
        display:     flex;
        align-items: center;
    }

    .ae-tone-muted   { color: var(--colour-text-tertiary); }
    .ae-tone-primary { color: var(--colour-primary); }
    .ae-tone-success { color: var(--colour-feedback-success); }
    .ae-tone-error   { color: var(--colour-feedback-error); }

    .ae-hint { color: var(--colour-text-tertiary); font-size: var(--font-size-xs); }

</style>
