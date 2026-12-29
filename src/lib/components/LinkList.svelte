<script lang="ts">

    import Icon from './Icon.svelte';

    export interface LinkItem {
        label:     string;
        href:      string;
        icon?:     string;
        badge?:    string | number;
        current?:  boolean;
        external?: boolean;
        disabled?: boolean;
        /** Acts in place of going anywhere: drawn as a button that looks the same. */
        onclick?:  () => void;
    }

    interface Props {
        items:    LinkItem[];
        label?:   string;
        divided?: boolean;
        compact?: boolean;
        /** Laid out across, wrapping, as a site's menu; down otherwise. */
        across?:  boolean;
        /** A trail of breadcrumbs: across, small, a separator between, the last as the page it's
            on (plain text, `aria-current`), in a `nav` named by `label`. */
        breadcrumbs?: boolean;
    }

    let {
        items,
        label,
        divided  = false,
        compact  = false,
        across   = false,
        breadcrumbs = false,
    }: Props = $props();

</script>

{#snippet list()}
<ul
    class="ll-root"
    class:ll-divided={divided}
    class:ll-compact={compact}
    class:ll-across={across || breadcrumbs}
    class:ll-crumbs={breadcrumbs}
    role="list"
    aria-label={breadcrumbs ? undefined : label}
>
    {#each items as item, i}
        <li class="ll-item">
            {#if breadcrumbs && i === items.length - 1}
                <span class="ll-link is-current" aria-current="page"><span class="ll-label">{item.label}</span></span>
            {:else}
            {#snippet inside()}
                {#if item.icon}
                    <span class="ll-icon">
                        <Icon icon={item.icon} size="1rem" colour="currentColor" />
                    </span>
                {/if}
                <span class="ll-label">{item.label}</span>
                {#if item.external}
                    <span class="ll-ext" aria-hidden="true">
                        <Icon icon="lucide:external-link" size="0.75rem" colour="currentColor" />
                    </span>
                {/if}
                {#if item.badge !== undefined}
                    <span class="ll-badge">{item.badge}</span>
                {/if}
            {/snippet}
            {#if item.onclick}
                <button type="button" class="ll-link ll-button" class:is-current={item.current} onclick={item.onclick}>{@render inside()}</button>
            {:else}
            <a
                class="ll-link"
                class:is-current={item.current}
                class:is-disabled={item.disabled}
                href={item.disabled ? undefined : item.href}
                target={item.external ? '_blank' : undefined}
                rel={item.external ? 'noopener noreferrer' : undefined}
                aria-current={item.current ? 'page' : undefined}
                aria-disabled={item.disabled || undefined}
            >
                {@render inside()}
            </a>
            {/if}
            {/if}
        </li>
    {/each}
</ul>
{/snippet}

{#if breadcrumbs}
    <nav aria-label={label}>{@render list()}</nav>
{:else}
    {@render list()}
{/if}

<style>

    .ll-root {
        list-style:     none;
        padding:        0;
        margin:         0;
        display:        flex;
        flex-direction: column;
    }

    .ll-divided .ll-item + .ll-item {
        border-top: var(--border-width-sm) solid var(--colour-border-default);
    }

    .ll-link {
        display:         flex;
        align-items:     center;
        gap:             var(--space-xs);
        padding:         var(--space-sm) 0;
        font-family:     var(--font-family-body);
        font-size:       var(--font-size-sm);
        color:           var(--colour-text-secondary);
        text-decoration: none;
        transition:      color var(--duration-fast) var(--ease-out);
    }

    .ll-compact .ll-link { padding: var(--space-2xs) 0; }

    .ll-button {
        inline-size: 100%;
        border:      none;
        background:  none;
        text-align:  start;
        cursor:      pointer;
    }

    .ll-button:focus-visible { outline: none; box-shadow: var(--shadow-focus-ring); }

    /* Across, as a menu: side by side, wrapping, a divider between them standing up, spaced
       on both sides. */
    .ll-across {
        flex-direction: row;
        flex-wrap:      wrap;
        row-gap:        var(--space-2xs);
    }

    .ll-across .ll-item + .ll-item { margin-inline-start: var(--space-md); }

    .ll-across.ll-divided .ll-item + .ll-item {
        border-top:           none;
        border-inline-start:  var(--border-width-sm) solid var(--colour-border-default);
        padding-inline-start: var(--space-md);
    }

    /* Breadcrumbs: small and quiet, tight, a separator drawn between (turned round for a language
       written right to left), the page it's on in the text's own colour, not a link. */
    .ll-crumbs { column-gap: 0; }

    /* Over the page's own list rules (`li` has an indent and a pull of its own). */
    .ll-crumbs .ll-item { display: flex; align-items: center; padding-inline-start: 0; margin: 0; }
    .ll-crumbs .ll-item + .ll-item { margin-inline-start: 0; }
    .ll-crumbs .ll-link { padding: 0; font-size: calc(var(--font-size-sm) * 0.9); }

    .ll-crumbs .ll-item + .ll-item::before {
        content:        "›" / "";
        margin-inline:  var(--space-3xs);
        font-size:      calc(var(--font-size-sm) * 0.9);
        color:          var(--colour-text-tertiary);
    }

    .ll-crumbs .ll-item + .ll-item:dir(rtl)::before { content: "‹" / ""; }
    .ll-crumbs .ll-link.is-current { color: var(--colour-text-primary); font-weight: inherit; }
    span.ll-link { cursor: default; }

    .ll-link:hover:not(.is-disabled) { color: var(--colour-text-primary); }

    .ll-link.is-current {
        color:       var(--colour-primary);
        font-weight: var(--font-weight-semibold);
    }

    .ll-link.is-disabled { opacity: 0.4; cursor: not-allowed; }

    .ll-icon { display: flex; flex-shrink: 0; }
    .ll-label { flex: 1; }
    .ll-ext   { display: flex; flex-shrink: 0; opacity: 0.5; }

    .ll-badge {
        display:         inline-flex;
        align-items:     center;
        justify-content: center;
        min-width:       1.25rem;
        height:          1.25rem;
        padding:         0 var(--space-3xs);
        border-radius:   var(--radius-pill);
        background:      var(--colour-state-hover);
        font-size:       var(--font-size-xs);
        font-weight:     var(--font-weight-bold);
        color:           var(--colour-text-secondary);
    }

</style>
