<script lang="ts">

    import { fade, fly } from 'svelte/transition';
    import { cubicOut }  from 'svelte/easing';
    import Icon          from './Icon.svelte';
    import Button        from './Button.svelte';
    import { portal } from '#lib/utils/portal.ts';
    import { holdFocus } from './modal-trap.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    type Variant = 'info' | 'warning' | 'error';

    interface Props {
        open?:          boolean;
        title:          string;
        description?:   string;
        variant?:       Variant;
        confirm_label?: string;
        onconfirm?:     () => void;
        onclose?:       () => void;
    }

    let {
        open          = $bindable(false),
        title,
        description,
        variant       = 'warning',
        confirm_label,
        onconfirm,
        onclose,
    }: Props = $props();

    const _uid     = `ad-${Math.floor(Math.random() * 1e8)}`;
    const title_id = `${_uid}-title`;
    const desc_id  = `${_uid}-desc`;

    const icons: Record<Variant, string> = {
        info:    'lucide:info',
        warning: 'lucide:triangle-alert',
        error:   'lucide:alert-circle',
    };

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

    function handle_confirm() {
        onconfirm?.();
        close();
    }


</script>

{#if open}
    <div
        use:portal
        class="ad-overlay"
        transition:fade={{ duration: 180 }}
    >
        <div
            class="ad-panel"
            role="alertdialog"
            aria-modal="true"
            aria-labelledby={title_id}
            aria-describedby={description ? desc_id : undefined}
            tabindex="-1"
            bind:this={panel_el}
            in:fly={{ y: 10, duration: 200, easing: cubicOut }}
            out:fade={{ duration: 140 }}
        >
            <div class="ad-icon-wrap ad-icon-{variant}">
                <Icon
                    icon={icons[variant]}
                    size="1.25rem"
                    colour="var(--ad-icon-colour)"
                />
            </div>

            <div class="ad-content">
                <h2 id={title_id} class="ad-title">{title}</h2>
                {#if description}
                    <p id={desc_id} class="ad-description">{description}</p>
                {/if}
            </div>

            <div class="ad-footer">
                <Button variant="solid" onclick={handle_confirm}>{confirm_label ?? t('OK')}</Button>
            </div>
        </div>
    </div>
{/if}

<style>

    .ad-overlay {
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

    .ad-panel {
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

    .ad-icon-wrap {
        display:         flex;
        align-items:     center;
        justify-content: center;
        width:           3rem;
        height:          3rem;
        border-radius:   var(--radius-circle);
        background:      var(--ad-icon-bg);
        flex-shrink:     0;
    }

    .ad-icon-info {
        --ad-icon-colour: var(--colour-feedback-info);
        --ad-icon-bg:     var(--colour-feedback-info-subtle);
    }

    .ad-icon-warning {
        --ad-icon-colour: var(--colour-feedback-warning);
        --ad-icon-bg:     var(--colour-feedback-warning-subtle);
    }

    .ad-icon-error {
        --ad-icon-colour: var(--colour-feedback-error);
        --ad-icon-bg:     var(--colour-feedback-error-subtle);
    }

    .ad-content {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .ad-title {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-md);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-primary);
        margin:      0;
        line-height: var(--font-leading-tight);
    }

    .ad-description {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-sm);
        color:       var(--colour-text-secondary);
        margin:      0;
        line-height: var(--font-leading-relaxed);
    }

    .ad-footer {
        padding-top: var(--space-xs);
        width:       100%;
    }

    .ad-footer :global(.btn) { width: 100%; }

</style>
