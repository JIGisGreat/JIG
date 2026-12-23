<!-- A phone's tab bar, as phones' own apps have it (iOS's tab bar, Material's navigation bar): a
     few places along the bottom of the screen, each an icon over its name, the one shown marked
     behind its icon, with a count when one has news. It draws as the theme's tabs
     (`--colour-tab-*`), as tall as `--phone-tab-bar-height` where that's set. Pressing the one
     shown again calls `onagain` (a phone's way back to that place's start). -->
<script lang="ts">

    import Icon from './Icon.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    export interface TabBarItem {
        label:  string;
        icon:   string;
        value:  string;
        badge?: number;
    }

    interface Props {
        items:       TabBarItem[];
        active?:     string;
        onchange?:   (value: string) => void;
        /** The tab shown, pressed again. */
        onagain?:    (value: string) => void;
        aria_label?: string;
    }

    let {
        items,
        active   = $bindable(''),
        onchange,
        onagain,
        aria_label,
    }: Props = $props();

    function select(value: string) {
        if (value === active) return onagain?.(value);
        active = value;
        onchange?.(value);
    }

</script>

<div class="tb-root" role="tablist" aria-label={aria_label ?? t('Tab navigation')}>
    {#each items as item (item.value)}
        <button
            class="tb-item"
            class:is-active={active === item.value}
            type="button"
            role="tab"
            aria-selected={active === item.value}
            onclick={() => select(item.value)}
        >
            <div class="tb-icon-wrap">
                <Icon icon={item.icon} size="1.375rem" colour="currentColor" />
                {#if item.badge && item.badge > 0}
                    <div class="tb-badge" role="img" aria-label={t(['{n} notification', '{n} notifications'], { n: item.badge })}>
                        {item.badge > 99 ? '99+' : item.badge}
                    </div>
                {/if}
            </div>
            <div class="tb-label">{item.label}</div>
        </button>
    {/each}
</div>

<style>

    .tb-root {
        display:            grid;
        grid-auto-flow:     column;
        grid-auto-columns:  minmax(0, 1fr);
        /* Room between the places' names, so a long one never touches the next. */
        column-gap:         var(--space-3xs);
        flex-shrink:        0;
        box-sizing:         border-box;
        height:             var(--phone-tab-bar-height, auto);
        padding:            var(--space-2xs) var(--space-xs);
        padding-block-end:  max(var(--space-2xs), env(safe-area-inset-bottom, var(--space-2xs)));
        background:         var(--colour-bg-surface);
        border-block-start: var(--border-width-sm) solid var(--colour-border-default);
    }

    .tb-item {
        all:             unset;
        box-sizing:      border-box;
        display:         flex;
        flex-direction:  column;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-3xs);
        min-width:       0;
        color:           var(--colour-tab-text);
        cursor:          pointer;
        transition:      color var(--duration-fast) var(--ease-out);
        -webkit-tap-highlight-color: transparent;
    }

    .tb-item:hover         { color: var(--colour-tab-text-selected); }
    .tb-item.is-active     { color: var(--colour-tab-text-selected); }
    .tb-item:focus-visible { box-shadow: var(--shadow-focus-ring); }

    /* The one shown is marked behind its icon. */
    .tb-icon-wrap {
        position:        relative;
        display:         flex;
        align-items:     center;
        justify-content: center;
        width:           min(3.5rem, 100%);
        height:          1.875rem;
        border-radius:   calc(var(--radius-xl) * var(--tab-roundness));
    }

    .is-active .tb-icon-wrap { background: var(--colour-tab-inner); }

    .tb-badge {
        position:         absolute;
        top:              0;
        inset-inline-end: var(--space-xs);
        min-width:        1rem;
        height:           1rem;
        padding:          0 var(--space-4xs);
        border-radius:    var(--radius-pill);
        background:       var(--colour-feedback-error);
        color:            var(--colour-text-on-primary);
        font-size:        var(--font-size-2xs);
        font-weight:      var(--font-weight-bold);
        display:          flex;
        align-items:      center;
        justify-content:  center;
        line-height:      1;
    }

    /* A name too long for its place is cut short; the tab's accessible name is still whole. */
    .tb-label {
        font-family:   var(--font-family-body);
        font-size:     var(--font-size-2xs);
        font-weight:   var(--font-weight-semibold);
        letter-spacing: -0.01em;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
        max-width:     100%;
    }

</style>
