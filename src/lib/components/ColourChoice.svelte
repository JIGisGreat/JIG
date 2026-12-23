<!-- A colour from a list or the user's own: a Select of `options` and Custom, with a swatch beside
     it that picks the custom one (`ColourPicker`'s `trigger`). Custom brings back the last colour
     of one's own picked here, for the session. The owner says what the swatch shows for a value
     (`swatch`, as CSS), since a list's values are its own names: an effect's colour and an icon's
     (`app/ThemeColourField.svelte`), a widget component's (`editors/layout/ColourField.svelte`). -->
<script lang="ts">

    import ColourPicker from './ColourPicker.svelte';
    import Select from './Select.svelte';
    import { cssHex, isHex } from '#lib/utils/css_colour.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        /** One of `options`' values, or `#rrggbb`. */
        value:    string;
        label:    string;
        options:  { value: string; label: string }[];
        /** The swatch's colour for a value, as CSS. */
        swatch:   (value: string) => string;
        /** Side panels; a page-wide form leaves it off (the label above). */
        compact?: boolean;
        /** A pick: one of the list's, or Custom. */
        onchange: (colour: string) => void;
        /** A colour of one's own as it's dragged or typed in the picker, many times; `onchange`
            when not given. */
        ontype?:  (colour: string) => void;
    }

    let { value, label, options, swatch, compact = true, onchange, ontype }: Props = $props();

    const own = $derived(isHex(value));
    // What Custom brings back after one of the list's was picked, for this session: at first the
    // theme's primary colour.
    let last_own = $state(cssHex('var(--colour-primary)').slice(0, 7));

    function pick(colour: string, each = onchange) {
        if (isHex(colour)) last_own = colour;
        each(colour);
    }

</script>

<div class="cc" class:is-compact={compact} class:is-regular={!compact}>
    <div class="cc-grow">
        <Select
            {compact}
            {label}
            options={[...options, { value: 'own', label: t('Custom') }]}
            value={own ? 'own' : value}
            onchange={(o) => o && pick(o.value === 'own' ? last_own : o.value)}
        />
    </div>
    <ColourPicker compact value={own ? value : last_own} onchange={(c) => pick(c.slice(0, 7).toLowerCase(), ontype ?? onchange)}>
        {#snippet trigger()}
            <span class="cc-swatch" style="--cc-colour: {swatch(value)}" aria-label={t('Choose a colour of your own')} data-tooltip={tip('Choose a colour of your own')}></span>
        {/snippet}
    </ColourPicker>
</div>

<style>

    .cc {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
    }

    .cc.is-compact { height: var(--control-compact-height); }

    .cc-grow {
        flex:      1;
        min-width: 0;
    }

    .cc-swatch {
        display:       block;
        width:         1.75rem;
        height:        var(--control-compact-height);
        border-radius: var(--radius-sm);
        border:        var(--border-width-sm) solid var(--colour-border-default);
        background:    var(--cc-colour);
    }

    /* Beside a field with its label above, the swatch is as tall as the field. */
    .is-regular { align-items: flex-end; }
    .is-regular .cc-swatch { width: 2.5rem; height: 2.5rem; }

</style>
