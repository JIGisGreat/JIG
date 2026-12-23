<!-- A colour from the theme or the user's own: Primary, Accent or Custom, with a swatch beside it
     that picks the custom one (the design system's `ColourChoice`). An effect's colour
     (docs/editors/window/backgrounds.md#effect-settings), a maximized area's outline
     (docs/editors/preferences/themes.md) and an icon's (IconDialog) use it; an icon's offers none
     first, empty, drawn in the text's colour. -->
<script lang="ts">

    import ColourChoice from '#lib/components/ColourChoice.svelte';
    import { effectColour } from './appearance.svelte.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        /** `primary`, `accent`, or `#rrggbb`. */
        value:    string;
        label?:   string;
        /** Side panels; a page-wide form leaves it off (labels above). */
        compact?: boolean;
        /** The name of a first choice that's no colour (empty): "Default". */
        none?:    string;
        onchange: (colour: string) => void;
    }

    let { value, label, compact = true, none, onchange }: Props = $props();

    const COLOURS = $derived([
        ...(none ? [{ value: '', label: none }] : []),
        { value: 'primary', label: t('Primary') },
        { value: 'accent', label: t('Accent') }
    ]);

</script>

<ColourChoice {compact} label={label ?? t('Colour')} {value} options={COLOURS} {onchange}
    swatch={(v) => (v ? effectColour(v) : 'var(--colour-text-primary)')} />
