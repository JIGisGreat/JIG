<!-- One thing's information in one bordered line (docs/editors/window/forms.md#forms): a status
     icon, its name, a few details each after a rule, and its actions on the right, icon buttons
     with tooltips where they can be. What says more (a line on what it's for, a field, progress)
     goes under the line inside the same border; `badges`, beside its name, says what's notable
     about it (an SSH key's Replaced or Due). Anything else given (role, aria-label) goes on the
     frame. -->
<script module lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';

    export type LineStatus = 'success' | 'warning' | 'error' | 'busy' | 'none';
    export type LineDetail = string | { text: string; tooltip?: string; mono?: boolean };

    const ICONS: Record<LineStatus, string> = {
        success: 'lucide:circle-check',
        warning: 'lucide:triangle-alert',
        error:   'lucide:circle-x',
        busy:    'lucide:loader',
        none:    'lucide:circle-dashed'
    };

    const part = (d: LineDetail) => (typeof d === 'string' ? { text: d } : d);

    /** What the status icon says when the caller gives nothing. */
    const SAID: Record<LineStatus, () => string> = {
        success: () => t('Done'),
        warning: () => t('Warning'),
        error:   () => t('Error'),
        busy:    () => t('Busy'),
        none:    () => t('None')
    };

</script>

<script lang="ts">

    import type { Snippet } from 'svelte';
    import type { HTMLAttributes } from 'svelte/elements';
    import Icon from './Icon.svelte';
    import Spinner from './Spinner.svelte';

    interface Props extends HTMLAttributes<HTMLDivElement> {
        title:     string;
        /** The icon's colour and, unless `icon` is given, the icon. */
        status?:   LineStatus;
        icon?:     string;
        /** Said by the status icon, as a tooltip and to a screen reader. */
        said?:     string;
        details?:  LineDetail[];
        /** Beside the name: badges for what's notable about it. */
        badges?:   Snippet;
        actions?:  Snippet;
        /** Under the line, inside its border. */
        children?: Snippet;
        /** Dense, for a sidebar: smaller padding, and the details under the name. */
        compact?:  boolean;
    }

    let {
        title,
        status   = 'none',
        icon,
        said,
        details  = [],
        badges,
        actions,
        children,
        compact  = false,
        ...rest
    }: Props = $props();

</script>

<div {...rest} class="sl" class:is-compact={compact}>
    <div class="sl-line">
        <div class="sl-icon is-{status}" role="img" aria-label={said ?? SAID[status]()} data-tooltip={said}>
            {#if status === 'busy' && !icon}
                <Spinner size="0.875rem" colour="currentColor" />
            {:else}
                <Icon icon={icon ?? ICONS[status]} size="1em" colour="currentColor" />
            {/if}
        </div>
        <div class="sl-title">{title}</div>
        {#if badges}<div class="sl-badges">{@render badges()}</div>{/if}
        {#each details as d, i (i)}
            {@const p = part(d)}
            <div class="sl-detail" class:is-mono={p.mono} data-tooltip={p.tooltip}>{p.text}</div>
        {/each}
        {#if actions}<div class="sl-actions">{@render actions()}</div>{/if}
    </div>
    {#if children}<div class="sl-body">{@render children()}</div>{/if}
</div>

<style>

    .sl {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        padding-block:        var(--space-2xs);
        padding-inline:        var(--space-sm) var(--space-2xs);
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-lg);
        background:     var(--colour-bg-surface);
    }

    .sl-line {
        display:     flex;
        align-items: center;
        flex-wrap:   wrap;
        gap:         var(--space-xs) var(--space-sm);
        min-height:  1.75rem;
    }

    .sl-icon { display: flex; flex-shrink: 0; color: var(--colour-text-tertiary); }
    .sl-icon.is-success { color: var(--colour-feedback-success-text); }
    .sl-icon.is-warning { color: var(--colour-feedback-warning-text); }
    .sl-icon.is-error   { color: var(--colour-feedback-error-text); }

    .sl-title {
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-primary);
    }

    .sl-badges {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .sl-detail {
        min-width:     0;
        padding-inline-start:  var(--space-sm);
        border-inline-start:   var(--border-width-sm) solid var(--colour-border-default);
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
        color:         var(--colour-text-secondary);
    }

    .sl-detail.is-mono { font-family: var(--font-family-mono, monospace); }

    .sl-actions {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        margin-inline-start: auto;
    }

    .sl-body {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        padding-block:        0 var(--space-2xs);
        padding-inline:        calc(1em + var(--space-sm)) var(--space-xs);
        color:          var(--colour-text-tertiary);
        line-height:    var(--font-leading-relaxed);
    }

    /* In a sidebar: the details under the name, one a line, without rules. */
    .is-compact { padding: var(--space-2xs) var(--space-xs); gap: var(--space-2xs); }
    .is-compact .sl-line { display: grid; grid-template-columns: auto 1fr auto; gap: 0 var(--space-xs); }
    .is-compact .sl-detail { grid-column: 2 / 4; padding-inline-start: 0; border-inline-start: none; white-space: normal; }
    .is-compact .sl-title { overflow-wrap: anywhere; }
    .is-compact .sl-actions { grid-row: 1; grid-column: 3; }
    .is-compact .sl-body { padding: 0; }

</style>
