<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';

    type DisplayMode   = 'graphic' | 'text' | 'both';
    type LayoutMode    = 'row' | 'column';
    type OrderMode     = 'graphic-first' | 'text-first';
    type TransformMode = 'none' | 'uppercase' | 'lowercase' | 'capitalize';

    interface Props {
        src?:            string;
        text?:           string;
        display?:        DisplayMode;
        layout?:         LayoutMode;
        order?:          OrderMode;
        size?:           string;
        colour?:         string;
        font_colour?:    string;
        text_transform?: TransformMode;
    }

    let {
        src,
        text,
        display,
        layout         = 'row',
        order          = 'graphic-first',
        size           = 'var(--size-xl)',
        colour         = 'var(--colour-text-primary)',
        font_colour    = 'var(--colour-text-primary)',
        text_transform = 'none',
    }: Props = $props();

    const mode: DisplayMode = $derived(
        display     ? display   :
        src && text ? 'both'    :
        src         ? 'graphic' :
                      'text'
    );

</script>

<div
    class="logo logo-{layout}"
    class:reverse={order === 'text-first'}
    style="--logo-colour: {colour}; --logo-font-colour: {font_colour}; --logo-size: {size};"
>
    {#if (mode === 'graphic' || mode === 'both') && src}
        <span
            class="logo-graphic"
            style="--logo-src: url('{src}');"
            role="img"
            aria-label={text ?? t('Logo')}
        ></span>
    {/if}
    {#if (mode === 'text' || mode === 'both') && text}
        <span class="logo-text" style="text-transform: {text_transform};">{text}</span>
    {/if}
</div>

<style>

    .logo {
        display:     inline-flex;
        align-items: center;
        gap:         var(--space-sm);
    }

    .logo-column {
        flex-direction: column;
    }

    .logo.reverse {
        flex-direction: row-reverse;
    }

    .logo-column.reverse {
        flex-direction: column-reverse;
    }

    .logo-graphic {
        display:               block;
        flex-shrink:           0;
        width:                 var(--logo-size);
        height:                var(--logo-size);
        background-color:      var(--logo-colour);
        mask-image:            var(--logo-src);
        -webkit-mask-image:    var(--logo-src);
        mask-size:             contain;
        -webkit-mask-size:     contain;
        mask-repeat:           no-repeat;
        -webkit-mask-repeat:   no-repeat;
        mask-position:         center;
        -webkit-mask-position: center;
    }

    .logo-text {
        font-family: var(--font-family-body);
        font-weight: var(--font-weight-semibold);
        font-size:   var(--font-size-md);
        color:       var(--logo-font-colour);
        white-space: nowrap;
    }

</style>
