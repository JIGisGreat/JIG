<!-- The design system's development page (docs/graph/charts.md#the-gallery), while developing:
     the chart gallery, each with the time it took to draw, as the browser suite reads them. -->
<script lang="ts">

    import Chart from '#lib/components/Chart.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { gallery } from './chart-gallery.ts';

    const charts = gallery();
    const drawn: Record<string, number> = $state({});

</script>

<div class="dev">
    <h1 class="dev-heading">{t('Charts')}</h1>
    <div class="dev-grid">
        {#each charts as c (c.id)}
            <div class="dev-card" data-chart={c.id}>
                <div class="dev-name" translate="no">{c.name}</div>
                <Chart option={c.option} aria_label={c.name} ondrawn={(ms) => { drawn[c.id] = ms; }} />
                <div class="dev-time" data-drawn={drawn[c.id] ?? ''}>
                    {drawn[c.id] === undefined ? '' : t('Finished in {ms} ms', { ms: Math.round(drawn[c.id]) })}
                </div>
            </div>
        {/each}
    </div>
</div>

<style>

    .dev {
        block-size:  100vh;
        overflow:    auto;
        padding:     var(--space-lg);
        background:  var(--colour-bg-base);
        color:       var(--colour-text-primary);
        font-family: var(--font-family-body);
    }

    .dev-heading {
        margin:    0 0 var(--space-md);
        font-size: var(--font-size-xl);
    }

    .dev-grid {
        display:               grid;
        grid-template-columns: repeat(auto-fill, minmax(min(100%, 24rem), 1fr));
        gap:                   var(--space-md);
    }

    .dev-card {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        padding:        var(--space-sm);
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-lg);
        background:     var(--colour-bg-surface);
    }

    .dev-name {
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-semibold);
    }

    .dev-time {
        min-block-size: 1lh;
        color:          var(--colour-text-tertiary);
        font-size:      var(--font-size-2xs);
    }

</style>
