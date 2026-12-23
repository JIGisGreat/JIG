<script lang="ts">

    import type { Snippet } from 'svelte';
    import Icon             from './Icon.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    type Trend = 'up' | 'down' | 'neutral';

    interface Props {
        label:        string;
        value:        string | number;
        unit?:        string;
        trend?:       Trend;
        trend_value?: string;
        icon?:        string;
        icon_colour?: string;
        children?:    Snippet;
        /** Dense, for widgets and panels: less padding and a smaller value. */
        compact?:     boolean;
        /** Its surface's own look over the theme's, as an inline style: a widget's Layout
            (docs/editors/layout-editor/layout.md). */
        surface?: string;
    }

    let {
        surface,
        label,
        value,
        unit,
        trend,
        trend_value,
        icon,
        icon_colour = 'var(--colour-text-tertiary)',
        children,
        compact = false,
    }: Props = $props();

    const trend_icons: Record<Trend, string> = {
        up:      'lucide:trending-up',
        down:    'lucide:trending-down',
        neutral: 'lucide:minus',
    };

</script>

<div class="sc-root" class:is-compact={compact} style={surface}>
    <div class="sc-header">
        <span class="sc-label">{label}</span>
        {#if icon}
            <span class="sc-icon" aria-hidden="true">
                <Icon {icon} size="1rem" colour={icon_colour} />
            </span>
        {/if}
    </div>

    <div class="sc-value-row">
        <data class="sc-value" value={String(value)}>{value}</data>
        {#if unit}<span class="sc-unit">{unit}</span>{/if}
    </div>

    {#if trend || children}
        <div class="sc-footer">
            {#if trend && trend_value}
                <span class="sc-trend sc-trend-{trend}" aria-label={trend === 'up' ? t('Up {value}', { value: trend_value }) : trend === 'down' ? t('Down {value}', { value: trend_value }) : t('No change {value}', { value: trend_value })}>
                    <Icon icon={trend_icons[trend]} size="0.875rem" colour="currentColor" />
                    {trend_value}
                </span>
            {/if}
            {#if children}
                {@render children()}
            {/if}
        </div>
    {/if}
</div>

<style>

    .sc-root {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        padding:        var(--space-lg);
        background:     var(--colour-bg-surface);
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-xl);
    }

    .sc-root.is-compact {
        gap:           var(--space-3xs);
        padding:       var(--space-sm);
        border-radius: var(--radius-lg);
    }

    .sc-root.is-compact .sc-value { font-size: var(--font-size-xl); }

    .sc-header {
        display:         flex;
        align-items:     center;
        justify-content: space-between;
        gap:             var(--space-xs);
    }

    .sc-label {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-secondary);
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }

    .sc-icon {
        display:     flex;
        align-items: center;
        flex-shrink: 0;
    }

    .sc-value-row {
        display:     flex;
        align-items: baseline;
        gap:         var(--space-3xs);
    }

    .sc-value {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-3xl);
        font-weight: var(--font-weight-bold);
        color:       var(--colour-text-primary);
        line-height: var(--font-leading-none);
    }

    .sc-unit {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-medium);
        color:       var(--colour-text-secondary);
    }

    .sc-footer {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
    }

    .sc-trend {
        display:     inline-flex;
        align-items: center;
        gap:         var(--space-3xs);
        font-family: var(--font-family-body);
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-medium);
    }

    .sc-trend-up      { color: var(--colour-feedback-success-text); }
    .sc-trend-down    { color: var(--colour-feedback-error-text); }
    .sc-trend-neutral { color: var(--colour-text-secondary); }

</style>
