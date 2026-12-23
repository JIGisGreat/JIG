<script lang="ts">

    import { fade, fly } from 'svelte/transition';
    import { cubicOut }  from 'svelte/easing';
    import Icon          from './Icon.svelte';
    import Button        from './Button.svelte';
    import { portal } from '#lib/utils/portal.ts';
    import type { Snippet } from 'svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { holdFocus } from './modal-trap.ts';

    type Variant = 'default' | 'danger';

    interface Props {
        open?:          boolean;
        title:          string;
        description?:   string;
        variant?:       Variant;
        confirm_label?: string;
        cancel_label?:  string;
        /** The confirm button can't be pressed yet (a word still to be typed). */
        confirm_disabled?: boolean;
        /** More under the description: options, or a field to type a confirmation in. */
        children?:      Snippet;
        onconfirm?:     () => void;
        oncancel?:      () => void;
        onclose?:       () => void;
    }

    let {
        open          = $bindable(false),
        title,
        description,
        variant       = 'default',
        confirm_label,
        cancel_label,
        confirm_disabled = false,
        children,
        onconfirm,
        oncancel,
        onclose,
    }: Props = $props();

    const _uid       = `cd-${Math.floor(Math.random() * 1e8)}`;
    const title_id   = `${_uid}-title`;
    const desc_id    = `${_uid}-desc`;

    let panel_el: HTMLDivElement | undefined = $state();

    $effect(() => {
        if (open) {
            const prev = document.body.style.overflow;
            document.body.style.overflow = 'hidden';
            // Focus kept inside while it's open, and given back as it closes (./modal-trap.ts).
            const release = panel_el ? holdFocus(panel_el) : null;
            return () => { document.body.style.overflow = prev; release?.(); };
        }
    });

    function close() {
        open = false;
        onclose?.();
    }

    function handle_cancel() {
        oncancel?.();
        close();
    }

    function handle_confirm() {
        if (confirm_disabled) return;
        onconfirm?.();
        close();
    }

    function handle_keydown(e: KeyboardEvent) {
        if (open && e.key === 'Escape' && !e.defaultPrevented && !e.isComposing) handle_cancel();
    }


</script>

<svelte:window onkeydown={handle_keydown} />

{#if open}
    <div
        use:portal
        class="cd-overlay"
        role="presentation"
        onclick={(e) => { if (e.target === e.currentTarget) handle_cancel(); }}
        onkeydown={(e) => { if (e.key === 'Enter') handle_cancel(); }}
        transition:fade={{ duration: 180 }}
    >
        <div
            class="cd-panel"
            role="dialog"
            aria-modal="true"
            aria-labelledby={title_id}
            aria-describedby={description ? desc_id : undefined}
            tabindex="-1"
            bind:this={panel_el}
            in:fly={{ y: 10, duration: 200, easing: cubicOut }}
            out:fade={{ duration: 140 }}
        >
            <div class="cd-icon-wrap cd-icon-{variant}">
                <Icon
                    icon={variant === 'danger' ? 'lucide:triangle-alert' : 'lucide:help-circle'}
                    size="1.25rem"
                    colour="var(--cd-icon-colour)"
                />
            </div>

            <div class="cd-content">
                <h2 id={title_id} class="cd-title">{title}</h2>
                {#if description}
                    <p id={desc_id} class="cd-description">{description}</p>
                {/if}
                {#if children}
                    <!-- Keys typed here stay here (Enter on the overlay cancels). -->
                    <div class="cd-extra" role="presentation" onkeydown={(e) => e.key !== 'Escape' && e.stopPropagation()}>
                        {@render children()}
                    </div>
                {/if}
            </div>

            <div class="cd-footer">
                <Button variant="outline" onclick={handle_cancel}>{cancel_label ?? t('Cancel')}</Button>
                <Button variant={variant === 'danger' ? 'danger' : 'solid'} disabled={confirm_disabled} onclick={handle_confirm}>
                    {confirm_label ?? t('Confirm')}
                </Button>
            </div>
        </div>
    </div>
{/if}

<style>

    .cd-extra {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        margin-top:     var(--space-sm);
    }


    .cd-overlay {
        position:        fixed;
        inset:           0;
        z-index:         var(--z-modal);
        display:         flex;
        align-items:     center;
        justify-content: center;
        padding:         var(--space-lg);
        background:      color-mix(in srgb, var(--colour-bg-base) 75%, transparent);
        backdrop-filter: blur(var(--blur-light));
    }

    .cd-panel {
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-md);
        width:          100%;
        max-width:      22rem;
        background:     var(--colour-bg-surface);
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-xl);
        box-shadow:     var(--shadow-md);
        padding:        var(--space-xl) var(--space-lg) var(--space-lg);
        text-align:     center;
    }

    .cd-icon-wrap {
        display:         flex;
        align-items:     center;
        justify-content: center;
        width:           3rem;
        height:          3rem;
        border-radius:   var(--radius-circle);
        background:      var(--cd-icon-bg);
        flex-shrink:     0;
    }

    .cd-icon-default {
        --cd-icon-colour: var(--colour-accent);
        --cd-icon-bg:     color-mix(in srgb, var(--colour-accent) 12%, transparent);
    }

    .cd-icon-danger {
        --cd-icon-colour: var(--colour-feedback-error);
        --cd-icon-bg:     var(--colour-feedback-error-subtle);
    }

    /* Names in a title have no spaces to wrap at, so long ones break anywhere (715f). */
    .cd-content {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        max-width:      100%;
        overflow-wrap:  anywhere;
    }

    .cd-title {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-md);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-primary);
        margin:      0;
        line-height: var(--font-leading-tight);
    }

    .cd-description {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-sm);
        color:       var(--colour-text-secondary);
        margin:      0;
        line-height: var(--font-leading-relaxed);
    }

    .cd-footer {
        display:         flex;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-xs);
        width:           100%;
        padding-top:     var(--space-xs);
    }

</style>
