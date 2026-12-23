<!-- A widget placed on a dashboard (docs/editors/layout-editor/README.md): drawn as in the Layout
     Editor, with this placement's parameter values and what wires give them (carrying.svelte.ts,
     whose instance it is). Its controls' values and its data sources' runs are the placement's, for
     the session, so every area showing the dashboard shares them; runs go through the placement, so
     the queue and the log name the dashboard. Fitting its height
     (docs/editors/dashboard/placements.md#fitting-a-widget) is measured here, once its data sources
     have answered. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';

    import { findLayout, loadLayouts, layouts } from '#lib/editors/layout/layouts.svelte.ts';
    import { placementInstance } from './carrying.svelte.ts';
    import WidgetView from '#lib/editors/layout/WidgetView.svelte';
    import { fitting, isGoing, type DashboardInfo, type Placement } from './dashboards.svelte.ts';

    interface Props {
        dashboard: DashboardInfo;
        placement: Placement;
    }

    let { dashboard, placement }: Props = $props();

    if (!layouts.loaded) void loadLayouts();

    const widget = $derived(findLayout(placement.source));

    // svelte-ignore state_referenced_locally
    const scope = `${dashboard.id}/${placement.id}`;
    // svelte-ignore state_referenced_locally
    const inst = placementInstance(dashboard.id, placement.id);

    let view = $state<HTMLElement>();
    const busy = $derived((widget?.sources ?? []).some((s) => isGoing(inst.result(s.id))));

    /** The rows the placement needs for all of the widget to show: its header and the widget's
        content at its width, the widget taking no more height than that while it's measured. */
    function rows(el: HTMLElement): number {
        const body = el.parentElement;
        const item = el.closest<HTMLElement>('.dg-item');
        if (!body || !item) return placement.h;
        const was = el.style.cssText;
        el.style.minHeight = '0';
        el.style.flex = 'none';
        const content = el.offsetHeight;
        el.style.cssText = was;
        const needed = item.offsetHeight - body.offsetHeight + content;
        const { row_height, gap } = dashboard;
        return Math.max(1, Math.ceil((needed + gap) / (row_height + gap)));
    }

    // Fitted when asked (placed, or Fit Height), two frames after it's drawn and its data
    // sources have answered, so what they show is measured too.
    $effect(() => {
        const done = fitting.get(scope);
        const el = view;
        if (!done || !el || !widget || busy) return;
        let frame = requestAnimationFrame(() => {
            frame = requestAnimationFrame(() => {
                fitting.delete(scope);
                done(rows(el));
            });
        });
        return () => cancelAnimationFrame(frame);
    });

</script>

{#if widget}
    <WidgetView {inst} bind:element={view} />
{:else if layouts.loaded}
    <div class="wpl-note">{t('{why}. Undo its delete, or remove it in Edit mode.', { why: t('The widget is missing') })}</div>
{:else}
    <div class="wpl-muted">{t('Loading…')}</div>
{/if}

<style>

    .wpl-muted {
        color:     var(--colour-text-tertiary);
        font-size: var(--font-size-xs);
    }

    .wpl-note {
        padding:       var(--space-2xs) var(--space-xs);
        border-radius: var(--radius-sm);
        background:    color-mix(in srgb, var(--colour-feedback-warning) 14%, transparent);
        font-size:     var(--font-size-xs);
    }

</style>
