<script lang="ts">

    type BadgeType    = 'label' | 'dot' | 'count' | 'status';
    type BadgeColour  = 'neutral' | 'primary' | 'accent' | 'success' | 'info' | 'warning' | 'error';
    type BadgeVariant = 'ghost' | 'solid' | 'outline';
    type StatusType   = 'success' | 'info' | 'warning' | 'error' | 'unknown';

    interface Props {
        type?:    BadgeType;
        text?:    string;
        colour?:  BadgeColour;
        variant?: BadgeVariant;
        count?:   number;
        status?:  StatusType;
        /** Count and label badges: smaller, sized to the text around them (for compact controls
            and list rows). */
        compact?: boolean;
        /** Its surface's own look over the theme's, as an inline style: a widget's Layout
            (docs/editors/layout-editor/layout.md). */
        surface?: string;
    }

    let {
        surface,
        type    = 'label',
        text,
        colour  = 'neutral',
        variant = 'ghost',
        count   = 0,
        status  = 'unknown',
        compact = false,
    }: Props = $props();

</script>

{#if type === 'label'}
    <span class="chip chip-{colour} chip-{variant}" class:chip-compact={compact} style={surface}>{text}</span>
{:else if type === 'dot'}
    <span class="dot dot-{colour}"></span>
{:else if type === 'count'}
    <span class="count count-{colour}" class:count-compact={compact}>{count > 99 ? '99+' : count}</span>
{:else if type === 'status'}
    <span class="status status-{status}"></span>
{/if}

<style>

    /* ── Label ── */

    .chip {
        display:         inline-flex;
        align-items:     center;
        justify-content: center;
        border-radius:   calc(0.75rem * var(--tag-roundness));
        padding:         0 var(--space-xs);
        height:          1.5rem;
        font-family:     var(--font-family-body);
        font-size:       var(--font-size-xs);
        font-weight:     var(--font-weight-bold);
        letter-spacing:  var(--font-tracking-wider);
        text-transform:  uppercase;
        white-space:     nowrap;
        border:          var(--border-width-sm) solid transparent;
    }

    .chip-compact {
        height:         1.4em;
        padding:        0 var(--space-3xs);
        letter-spacing: normal;
    }

    .chip-neutral.chip-ghost  { background: var(--colour-tag-inner);                                                 color: var(--colour-tag-text); }
    .chip-primary.chip-ghost  { background: var(--colour-primary-subtle);                                            color: var(--colour-primary); }
    .chip-accent.chip-ghost   { background: color-mix(in srgb, var(--colour-accent) 15%, transparent);              color: var(--colour-accent); }
    .chip-success.chip-ghost  { background: var(--colour-feedback-success-subtle);                                   color: var(--colour-feedback-success); }
    .chip-info.chip-ghost     { background: var(--colour-feedback-info-subtle);                                      color: var(--colour-feedback-info); }
    .chip-warning.chip-ghost  { background: var(--colour-feedback-warning-subtle);                                   color: var(--colour-feedback-warning); }
    .chip-error.chip-ghost    { background: var(--colour-feedback-error-subtle);                                     color: var(--colour-feedback-error); }

    .chip-neutral.chip-solid  { background: var(--colour-text-secondary);           color: var(--colour-bg-surface); }
    .chip-primary.chip-solid  { background: var(--colour-primary);                  color: var(--colour-primary-subtle); }
    .chip-accent.chip-solid   { background: var(--colour-accent);                   color: var(--colour-bg-surface); }
    .chip-success.chip-solid  { background: var(--colour-feedback-success);         color: #fff; }
    .chip-info.chip-solid     { background: var(--colour-feedback-info);            color: #fff; }
    .chip-warning.chip-solid  { background: var(--colour-feedback-warning);         color: #fff; }
    .chip-error.chip-solid    { background: var(--colour-feedback-error);           color: #fff; }

    .chip-neutral.chip-outline { border-color: var(--colour-tag-outline);           color: var(--colour-tag-text); }
    .chip-primary.chip-outline { border-color: var(--colour-primary);               color: var(--colour-primary); }
    .chip-accent.chip-outline  { border-color: var(--colour-accent);                color: var(--colour-accent); }
    .chip-success.chip-outline { border-color: var(--colour-feedback-success);      color: var(--colour-feedback-success); }
    .chip-info.chip-outline    { border-color: var(--colour-feedback-info);         color: var(--colour-feedback-info); }
    .chip-warning.chip-outline { border-color: var(--colour-feedback-warning);      color: var(--colour-feedback-warning); }
    .chip-error.chip-outline   { border-color: var(--colour-feedback-error);        color: var(--colour-feedback-error); }

    /* ── Dot ── */

    .dot {
        display:       inline-block;
        width:         var(--space-xs);
        height:        var(--space-xs);
        border-radius: var(--radius-circle);
        flex-shrink:   0;
    }

    .dot-neutral { background-color: var(--colour-text-secondary); }
    .dot-primary { background-color: var(--colour-primary); }
    .dot-accent  { background-color: var(--colour-accent); }
    .dot-success { background-color: var(--colour-feedback-success); }
    .dot-info    { background-color: var(--colour-feedback-info); }
    .dot-warning { background-color: var(--colour-feedback-warning); }
    .dot-error   { background-color: var(--colour-feedback-error); }

    /* ── Count ── */

    .count {
        display:          inline-flex;
        align-items:      center;
        justify-content:  center;
        border-radius:    var(--radius-pill);
        min-width:        var(--space-md);
        height:           var(--space-md);
        padding:          var(--space-3xs);
        background-color: var(--colour-feedback-error);
        color:            var(--colour-feedback-error-text);
        font-family:      var(--font-family-mono);
        font-size:        var(--font-size-xs);
        font-weight:      var(--font-weight-bold);
        line-height:      1;
    }

    /* The default colour is error, as a notification count. */
    .count-neutral { background-color: var(--colour-text-tertiary);     color: var(--colour-bg-surface); }
    .count-primary { background-color: var(--colour-primary);           color: #fff; }
    .count-accent  { background-color: var(--colour-accent);            color: #fff; }
    .count-success { background-color: var(--colour-feedback-success);  color: #fff; }
    .count-info    { background-color: var(--colour-feedback-info);     color: #fff; }
    .count-warning { background-color: var(--colour-feedback-warning);  color: #fff; }
    .count-error   { background-color: var(--colour-feedback-error);    color: #fff; }

    .count-compact {
        min-width:   1.4em;
        height:      1.4em;
        padding:     0 0.35em;
        font-size:   0.85em;
    }

    /* ── Status ── */

    .status {
        display:       inline-block;
        width:         var(--space-xs);
        height:        var(--space-xs);
        border-radius: var(--radius-circle);
        flex-shrink:   0;
    }

    .status-success { background-color: var(--colour-feedback-success); }
    .status-info    { background-color: var(--colour-feedback-info); }
    .status-warning { background-color: var(--colour-feedback-warning); }
    .status-error   { background-color: var(--colour-feedback-error); }
    .status-unknown { background-color: var(--colour-feedback-undetermined); }

</style>
