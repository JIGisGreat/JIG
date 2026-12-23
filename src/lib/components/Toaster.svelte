<script lang="ts">
    import { fly, fade } from 'svelte/transition';
    import { cubicOut } from 'svelte/easing';
    import Icon from './Icon.svelte';
    import { toasts, dismiss, type ToastItem } from '#lib/state/toast.svelte.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    type Position = 'top-right' | 'top-left' | 'top-center'
                  | 'bottom-right' | 'bottom-left' | 'bottom-center';

    interface Props {
        position?: Position;
        /** Which toasts this one shows, when there's more than one; all by default. */
        shows?: (item: ToastItem) => boolean;
        /** How far from its edge it sits, past what's there (a header). */
        inset?: string;
    }

    let { position = 'bottom-right', shows, inset = '0px' }: Props = $props();

    const shown = $derived(shows ? toasts.filter(shows) : toasts);

    const is_top  = $derived(position.startsWith('top'));
    const fly_y   = $derived(is_top ? -10 : 10);

    const icons = {
        success: 'lucide:check',
        error:   'lucide:x-circle',
        info:    'lucide:info',
        warning: 'lucide:alert-triangle',
    } as const;
</script>

<div class="toaster toaster-{position}" style:--toaster-inset={inset} aria-live="polite" aria-atomic="false">
    {#each shown as item (item.id)}
        <div
            class="toast toast-{item.type}"
            role="status"
            in:fly={{ y: fly_y, duration: 220, easing: cubicOut }}
            out:fade={{ duration: 150 }}
        >
            <span class="toast-icon-wrap">
                <Icon icon={icons[item.type]} size="0.875rem" />
            </span>
            <span class="toast-message">{item.message}{#if item.count && item.count > 1}<span class="toast-count">{t('×{n}', { n: item.count })}</span>{/if}</span>
            <!-- Two or more go on a row of their own under the message. -->
            <div class="toast-actions" class:toast-actions-row={(item.actions?.length ?? 0) > 1}>
                {#each item.actions ?? [] as act (act.label)}
                    <button class="toast-action" type="button" onclick={() => { act.onclick(); dismiss(item.id); }}>
                        {act.label}
                    </button>
                {/each}
            </div>
            <button
                class="toast-close"
                type="button"
                onclick={() => dismiss(item.id)}
                aria-label={t('Dismiss')}
            >
                <Icon icon="lucide:x" size="0.875rem" />
            </button>
        </div>
    {/each}
</div>

<style>

    .toaster {
        position:       fixed;
        z-index:        var(--z-toast);
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        padding:        var(--space-md);
        pointer-events: none;
        max-width:      min(23rem, 90vw);
        width:          100%;
    }

    /* ---- Position variants ---- */

    .toaster-top-right    { top: var(--toaster-inset); inset-inline-end: 0; }
    .toaster-top-left     { top: var(--toaster-inset); inset-inline-start: 0; }
    .toaster-top-center   { top: var(--toaster-inset); left: 50%; transform: translateX(-50%); } /* physical: centred */

    /* Bottom positions: column-reverse anchors stack to the bottom edge */
    .toaster-bottom-right  { bottom: var(--toaster-inset); inset-inline-end: 0;                               flex-direction: column-reverse; }
    .toaster-bottom-left   { bottom: var(--toaster-inset); inset-inline-start: 0;                                flex-direction: column-reverse; }
    .toaster-bottom-center { bottom: var(--toaster-inset); left: 50%; transform: translateX(-50%); flex-direction: column-reverse; } /* physical: centred */

    /* ---- Toast card ---- */

    .toast {
        display:        flex;
        align-items:    center;
        gap:            var(--space-sm);
        background:     var(--colour-bg-surface);
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-xl);
        padding:        var(--space-sm) var(--space-sm) var(--space-sm) var(--space-sm);
        box-shadow:     var(--shadow-md);
        pointer-events: all;
        width:          100%;
        flex-wrap:      wrap;
    }

    /* ---- Icon circle ---- */

    .toast-icon-wrap {
        flex-shrink:     0;
        display:         flex;
        align-items:     center;
        justify-content: center;
        width:           2rem;
        height:          2rem;
        border-radius:   var(--radius-pill);
    }

    .toast-success .toast-icon-wrap {
        background: var(--colour-feedback-success-subtle);
        color:      var(--colour-feedback-success);
    }

    .toast-error .toast-icon-wrap {
        background: var(--colour-feedback-error-subtle);
        color:      var(--colour-feedback-error);
    }

    .toast-info .toast-icon-wrap {
        background: var(--colour-feedback-info-subtle);
        color:      var(--colour-feedback-info);
    }

    .toast-warning .toast-icon-wrap {
        background: var(--colour-feedback-warning-subtle);
        color:      var(--colour-feedback-warning);
    }

    /* ---- Message ---- */

    /* How many times it's been said, after its words. */
    .toast-count {
        margin-inline-start: var(--space-2xs);
        padding:             0 var(--space-3xs);
        border-radius:       var(--radius-sm);
        background:          var(--colour-state-hover);
        font-size:           var(--font-size-2xs);
        font-weight:         var(--font-weight-semibold);
        font-variant-numeric: tabular-nums;
        white-space:         nowrap;
    }

    .toast-message {
        flex:        1;
        min-width:   0;
        max-height:  9rem;
        overflow-y:  auto;
        overflow-wrap: anywhere;
        font-family: var(--font-family-body);
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-medium);
        color:       var(--colour-text-primary);
        line-height: var(--font-leading-tight);
    }

    /* ---- Actions ---- */

    .toast-actions {
        display:     flex;
        flex-shrink: 0;
        gap:         var(--space-xs);
    }

    .toast-actions:empty { display: none; }

    .toast-actions-row {
        order:           1;
        flex-basis:      100%;
        justify-content: flex-end;
    }

    .toast-action {
        flex-shrink:   0;
        padding:       var(--space-3xs) var(--space-sm);
        background:    none;
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-md);
        cursor:        pointer;
        font-family:   var(--font-family-body);
        font-size:     var(--font-size-xs);
        font-weight:   var(--font-weight-semibold);
        color:         var(--colour-text-primary);
    }

    .toast-action:hover         { background: var(--colour-state-hover); }
    .toast-action:focus-visible { box-shadow: var(--shadow-focus-ring); outline: none; }

    /* ---- Close button ---- */

    .toast-close {
        flex-shrink:     0;
        display:         flex;
        align-items:     center;
        justify-content: center;
        width:           1.5rem;
        height:          1.5rem;
        background:      none;
        border:          none;
        border-radius:   var(--radius-md);
        cursor:          pointer;
        color:           var(--colour-text-secondary);
        transition:      background var(--duration-fast) var(--ease-out),
                         color      var(--duration-fast) var(--ease-out);
    }

    .toast-close:hover {
        background: var(--colour-state-hover);
        color:      var(--colour-text-primary);
    }

</style>
