<script lang="ts">

    import type { Snippet } from 'svelte';
    import Spinner from './Spinner.svelte';
    import Icon    from './Icon.svelte';

    type Variant = 'solid' | 'outline' | 'ghost' | 'danger' | 'clear';
    type Size    = 'xs' | 'sm' | 'md' | 'lg';
    type Width   = 'fit' | 'full';

    interface Props {
        variant?:    Variant;
        size?:       Size;
        width?:      Width;
        loading?:    boolean;
        disabled?:   boolean;
        type?:       'button' | 'submit' | 'reset';
        href?:       string;
        /** With `href`, it opens in a new tab, as a link off the site does. */
        external?:   boolean;
        onclick?:    (e: MouseEvent) => void;
        icon?:       string;
        aria_label?: string;
        /** It opens a menu or dialog (`aria-haspopup`), and whether that's open (`aria-expanded`). */
        aria_haspopup?: 'menu' | 'dialog' | 'listbox' | 'true';
        aria_expanded?: boolean;
        /** The theme's tooltip (`data-tooltip`, shown by `TooltipLayer`); an icon-only button's name too, without `aria_label`. */
        tooltip?:    string;
        /** One compact-control row high, with the compact font (editor headers, toolbars).
            Sized by the `--control-compact-*` tokens, like the compact form components. */
        compact?:    boolean;
        /** Fully rounded: a pill, or a circle when it's only an icon (the chat's jump button). */
        round?:      boolean;
        /** Work it started, 0 to 100: a fill behind its label, which says how far (a download's
            progress on the Download button pressed). It isn't greyed, and clicks only with an `onclick`. */
        progress?:   number | null;
        prefix?:     Snippet;
        suffix?:     Snippet;
        children?:   Snippet;
        /** Its surface's own look over the theme's, as an inline style: a widget's Layout
            (docs/editors/layout-editor/layout.md). */
        surface?: string;
    }

    let {
        surface,
        variant    = 'solid',
        size       = 'md',
        width      = 'fit',
        loading    = false,
        disabled   = false,
        type       = 'button',
        href,
        external   = false,
        onclick,
        icon,
        aria_label,
        aria_haspopup,
        aria_expanded,
        tooltip,
        compact    = false,
        round      = false,
        progress   = null,
        prefix,
        suffix,
        children,
    }: Props = $props();

    const icon_only = $derived(!!icon && !children);
    const fill = $derived(progress == null ? null : Math.min(100, Math.max(0, progress)));

</script>

{#snippet content()}
    {#if fill != null}<span class="btn-fill" style="width: {fill}%"></span>{/if}
    <span class="btn-inner" class:hidden={loading}>
        {#if icon}
            <span class="btn-affix"><Icon {icon} size="1em" colour="currentColor" /></span>
        {:else if prefix}
            <span class="btn-affix">{@render prefix()}</span>
        {/if}
        {#if children}
            {@render children()}
        {/if}
        {#if suffix}
            <span class="btn-affix">{@render suffix()}</span>
        {/if}
    </span>
    {#if loading}
        <span class="btn-spinner">
            <Spinner size="1em" colour="currentColor" thickness="2px" />
        </span>
    {/if}
{/snippet}

{#if href}
    <a
        class="btn btn-{variant} btn-{size} btn-{width}"
        style={surface}
        class:loading
        class:btn-icon={icon_only}
        class:btn-compact={compact}
        class:btn-round={round}
        {href}
        target={external ? '_blank' : undefined}
        rel={external ? 'noopener noreferrer' : undefined}
        aria-label={aria_label ?? (children ? undefined : tooltip)}
        data-tooltip={tooltip}
        aria-busy={loading}
    >
        {@render content()}
    </a>
{:else}
    <button
        class="btn btn-{variant} btn-{size} btn-{width}"
        style={surface}
        class:loading
        class:btn-icon={icon_only}
        class:btn-compact={compact}
        class:btn-round={round}
        class:btn-progress={fill != null}
        class:btn-still={fill != null && !onclick}
        {type}
        disabled={disabled || loading}
        aria-label={aria_label ?? (children ? undefined : tooltip)}
        data-tooltip={tooltip}
        aria-busy={loading || fill != null}
        aria-haspopup={aria_haspopup}
        aria-expanded={aria_expanded}
        {onclick}
    >
        {@render content()}
    </button>
{/if}

<style>

    .btn {
        display:         inline-flex;
        align-items:     center;
        justify-content: center;
        position:        relative;
        /* Never squeezed in a row: an icon's button would shrink round its icon. */
        flex-shrink:     0;
        font-family:     var(--font-family-body);
        font-size:       var(--font-size-sm);
        font-weight:     var(--font-weight-semibold);
        line-height:     var(--font-leading-none);
        padding:         var(--space-2xs) var(--space-xs);
        /* Its kind's roundness (docs/library/themes.md#controls), whatever its size. */
        --btn-round:     var(--button-roundness);
        border-radius:   calc(var(--radius-md) * var(--btn-round));
        border:          var(--border-width-sm) solid transparent;
        cursor:          pointer;
        white-space:     nowrap;
        text-decoration: none;
        transition:      background-color var(--duration-fast) var(--ease-out),
                         border-color     var(--duration-fast) var(--ease-out),
                         color            var(--duration-fast) var(--ease-out),
                         box-shadow       var(--duration-fast) var(--ease-out);
    }

    .btn:focus-visible {
        outline:    none;
        box-shadow: var(--shadow-focus-ring);
    }

    /* Still hovered, so a disabled button's tooltip shows (saying why, often), as Blender's do. */
    .btn:disabled,
    .btn.loading {
        opacity: 0.5;
        cursor:  default;
    }

    /* A link has no `disabled` to stop the click. */
    a.btn.loading { pointer-events: none; }

    /* Variants */

    /* Each variant is a kind of control, drawn in its colours (docs/library/themes.md#controls). */

    .btn-solid {
        --btn-round:      var(--button-primary-roundness);
        background-color: var(--colour-button-primary-inner);
        --btn-text:       var(--colour-button-primary-text);
        color:            var(--btn-text);
        border-color:     var(--colour-button-primary-outline);
    }
    .btn-solid:not(:disabled, .loading):hover  {
        background-color: color-mix(in srgb, var(--colour-button-primary-inner), var(--colour-text-primary) 20%);
        border-color:     color-mix(in srgb, var(--colour-button-primary-outline), var(--colour-text-primary) 20%);
    }
    .btn-solid:not(:disabled, .loading):active { filter: brightness(0.92); }

    .btn-outline {
        background-color: var(--colour-button-inner);
        --btn-text:       var(--colour-button-text);
        color:            var(--btn-text);
        border-color:     var(--colour-button-outline);
    }
    .btn-outline:not(:disabled, .loading):hover { background-color: var(--colour-state-hover); border-color: var(--colour-text-secondary); }

    .btn-ghost {
        --btn-round:      var(--button-tool-roundness);
        background-color: var(--colour-button-tool-inner);
        --btn-text:       var(--colour-button-tool-text);
        color:            var(--btn-text);
        border-color:     transparent;
    }
    .btn-ghost:not(:disabled, .loading):hover { background-color: var(--colour-state-hover); color: var(--colour-text-primary); }

    .btn-danger {
        background-color: var(--colour-feedback-error);
        --btn-text:       var(--colour-feedback-error-subtle);
        color:            var(--btn-text);
        border-color:     var(--colour-feedback-error);
    }
    .btn-danger:not(:disabled, .loading):hover { filter: brightness(0.9); }

    .btn-clear {
        background-color: transparent;
        --btn-text:       var(--colour-text-secondary);
        color:            var(--btn-text);
        border-color:     transparent;
        padding-inline-start:     0;
        padding-inline-end:    0;
    }
    .btn-clear:not(:disabled, .loading):hover { color: var(--colour-text-primary); }

    /* Sizes */

    .btn-sm {
        font-size:     var(--font-size-2xs);
        padding:       var(--space-4xs) var(--space-2xs);
        border-radius: calc(var(--radius-sm) * var(--btn-round));
    }

    /* For dense headers and rows, such as node headers. */
    .btn-xs {
        font-size:     var(--font-size-2xs);
        padding:       0 var(--space-3xs);
        border-radius: calc(var(--radius-sm) * var(--btn-round));
    }

    .btn-lg {
        font-size:     var(--font-size-md);
        padding:       var(--space-sm) var(--space-lg);
        border-radius: calc(var(--radius-lg) * var(--btn-round));
    }

    /* Width */

    .btn-full { width: 100%; }
    .btn-fit  { width: fit-content; }

    /* Icon-only — square padding so the button is visually balanced */

    .btn-icon         { padding: var(--space-xs); }
    .btn-icon.btn-xs  { padding: var(--space-3xs); font-size: var(--font-size-xs); }
    .btn-icon.btn-sm  { padding: var(--space-2xs); font-size: var(--font-size-sm); }
    .btn-icon.btn-lg  { padding: var(--space-sm); }

    /* Compact: one compact-control row high, whatever the size */

    .btn.btn-compact {
        height:        var(--control-compact-height);
        padding:       0 var(--control-compact-padding);
        font-size:     var(--control-compact-font-size);
        font-weight:   var(--font-weight-normal);
        border-radius: calc(var(--control-compact-radius) * var(--btn-round));
    }

    .btn.btn-compact.btn-icon {
        width:   var(--control-compact-height);
        padding: 0;
    }

    .btn-compact .btn-inner { gap: var(--space-2xs); }

    .btn.btn-round { border-radius: var(--radius-pill); }

    /* Progress: the fill grows behind the label, which stays readable over it. */
    .btn.btn-progress { overflow: hidden; }
    .btn.btn-still    { cursor: default; }

    .btn-fill {
        position:         absolute;
        inset-block:      0;
        inset-inline-start: 0;
        background-color: color-mix(in srgb, var(--colour-progress-item) 35%, transparent);
        transition:       width var(--duration-fast) var(--ease-out);
        pointer-events:   none;
    }

    .btn-progress .btn-inner { position: relative; font-variant-numeric: tabular-nums; }

    /* Inner layout */

    /* A link drawn as a button keeps its style's colour, not a link's when pointed at or
       visited; its own hover rules, more specific, still change it. */
    a.btn:is(:link, :visited, :hover, :active) { color: var(--btn-text, inherit); }

    /* Its parts are spans, which the base layer gives the page's text colour and size: they take
       the button's, wherever it's drawn (a published page has no window's resets). */
    .btn-inner,
    .btn-affix,
    .btn-spinner {
        color:       inherit;
        font-family: inherit;
        font-size:   inherit;
        line-height: inherit;
    }

    .btn-inner {
        display:     inline-flex;
        align-items: center;
        gap:         var(--space-xs);
    }

    .btn-inner.hidden { visibility: hidden; }

    .btn-affix {
        display:     flex;
        align-items: center;
    }

    .btn-spinner {
        position:  absolute;
        inset:     0;
        display:   flex;
        align-items:     center;
        justify-content: center;
    }

</style>
