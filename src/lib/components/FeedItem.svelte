<script lang="ts">

    import Avatar from './Avatar.svelte';
    import Icon   from './Icon.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        title:      string;
        body?:      string;
        time?:      string;
        avatar_name?: string;
        avatar_src?:  string;
        icon?:        string;
        variant?:     'default' | 'success' | 'info' | 'warning' | 'error';
        read?:        boolean;
        href?:        string;
        /** The link opens in a new tab, as one to another site does. */
        external?:    boolean;
        ondismiss?:   () => void;
        onread?:      () => void;
    }

    let {
        title,
        body,
        time,
        avatar_name,
        avatar_src,
        icon,
        variant   = 'default',
        read      = false,
        href,
        external  = false,
        ondismiss,
        onread,
    }: Props = $props();

    const variant_colour: Record<string, string> = {
        default: 'var(--colour-accent)',
        success: 'var(--colour-feedback-success)',
        info:    'var(--colour-feedback-info)',
        warning: 'var(--colour-feedback-warning)',
        error:   'var(--colour-feedback-error)',
    };

    const accent = $derived(variant_colour[variant]);

</script>

<article class="fi-root" class:fi-unread={!read}>
    <!-- Unread indicator -->
    {#if !read}
        <span class="fi-dot" style="--fi-accent: {accent};" aria-label={t('Unread')}></span>
    {/if}

    <!-- Icon / Avatar -->
    <div class="fi-icon">
        {#if avatar_name || avatar_src}
            <Avatar name={avatar_name} profile_picture={avatar_src} size="var(--size-2xl)" />
        {:else if icon}
            <div class="fi-icon-wrap" style="--fi-accent: {accent};">
                <Icon {icon} size="1rem" colour="var(--colour-bg-surface)" />
            </div>
        {/if}
    </div>

    <!-- Content -->
    <div class="fi-content">
        {#if href}
            <a class="fi-title" {href} target={external ? '_blank' : undefined} rel={external ? 'noopener noreferrer' : undefined}>{title}</a>
        {:else}
            <p class="fi-title">{title}</p>
        {/if}
        {#if body}
            <p class="fi-body">{body}</p>
        {/if}
        {#if time}
            <time class="fi-time">{time}</time>
        {/if}
    </div>

    <!-- Actions -->
    <div class="fi-actions">
        {#if onread && !read}
            <button class="fi-action" onclick={onread} data-tooltip={tip('Mark as read')} aria-label={t('Mark as read')}>
                <Icon icon="lucide:check" size="0.875rem" colour="currentColor" />
            </button>
        {/if}
        {#if ondismiss}
            <button class="fi-action" onclick={ondismiss} data-tooltip={tip('Dismiss')} aria-label={t('Dismiss notification')}>
                <Icon icon="lucide:x" size="0.875rem" colour="currentColor" />
            </button>
        {/if}
    </div>
</article>

<style>

    .fi-root {
        position:    relative;
        display:     grid;
        grid-template-columns: auto 1fr auto;
        align-items: start;
        gap:         var(--space-sm);
        padding:     var(--space-sm) var(--space-md);
        background:  transparent;
        transition:  background var(--duration-fast) var(--ease-out);
    }

    .fi-root:hover {
        background: var(--colour-state-hover);
    }

    .fi-unread {
        background: color-mix(in srgb, var(--colour-accent) 4%, transparent);
    }

    .fi-unread:hover {
        background: color-mix(in srgb, var(--colour-accent) 8%, transparent);
    }

    .fi-dot {
        position: absolute;
        inset-inline-start:     var(--space-2xs);
        top:      50%;
        transform: translateY(-50%);
        width:    0.4375rem;
        height:   0.4375rem;
        border-radius: var(--radius-circle);
        background: var(--fi-accent);
        flex-shrink: 0;
    }

    .fi-icon {
        display:     flex;
        align-items: flex-start;
        padding-top: 0.125rem;
    }

    .fi-icon-wrap {
        width:           2rem;
        height:          2rem;
        border-radius:   var(--radius-circle);
        background:      var(--fi-accent);
        display:         flex;
        align-items:     center;
        justify-content: center;
        flex-shrink:     0;
    }

    .fi-content {
        display:        flex;
        flex-direction: column;
        gap:            2px;
        min-width:      0;
    }

    .fi-title {
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-primary);
        margin:      0;
        text-decoration: none;
    }

    a.fi-title:hover {
        color: var(--colour-accent);
    }

    .fi-body {
        font-size:     var(--font-size-sm);
        color:         var(--colour-text-secondary);
        margin:        0;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

    .fi-time {
        font-size: var(--font-size-xs);
        color:     var(--colour-text-secondary);
    }

    .fi-actions {
        display:     flex;
        gap:         var(--space-2xs);
        align-items: center;
        opacity:     0;
        transition:  opacity var(--duration-fast) var(--ease-out);
    }

    .fi-root:hover .fi-actions,
    .fi-root:focus-within .fi-actions {
        opacity: 1;
    }

    .fi-action {
        all:             unset;
        display:         flex;
        align-items:     center;
        justify-content: center;
        width:           1.5rem;
        height:          1.5rem;
        border-radius:   var(--radius-md);
        cursor:          pointer;
        color:           var(--colour-text-secondary);
        transition:      background var(--duration-fast) var(--ease-out),
                         color      var(--duration-fast) var(--ease-out);
    }

    .fi-action:hover {
        background: var(--colour-state-hover);
        color:      var(--colour-text-primary);
    }

</style>
