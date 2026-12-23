<!-- A component's colour (./colours.ts): one of the theme's, from its menu, or Custom, with a swatch
     beside it that picks the user's own (the design system's `ColourChoice`), drawn as what it
     colours shows it. A text colour, a Button's fill, a Shape's, or a Layout's background or
     border (./layout.ts), the theme's own swatched as the theme draws it (./theme-values.ts). -->
<script lang="ts">

    import ColourChoice from '#lib/components/ColourChoice.svelte';
    import type { Choice } from './components.ts';
    import { fillColour, shapeColour, textColour } from './colours.ts';
    import { backgroundColour, borderColour } from './layout.ts';

    interface Props {
        /** One of `options`' values, or `#rrggbb`. */
        value:    string;
        label:    string;
        options:  Choice[];
        /** What it colours, which the swatch shows it as. */
        kind?:    'colour' | 'fill' | 'background' | 'border' | 'shape';
        /** The theme's colour as the page draws it, the swatch of its option (`THEME`, or a
            Colour's Normal) when it's known. */
        theme?:   { value: string; swatch?: string };
        /** One picked from the list, or Custom: saved at once. */
        onpick:   (colour: string) => void;
        /** One of one's own as it's dragged or typed in the picker. */
        ontype:   (colour: string) => void;
    }

    let { value, label, options, kind = 'colour', theme, onpick, ontype }: Props = $props();

    const SWATCH = {
        colour:     textColour,
        fill:       (v: string) => fillColour(v).fill,
        background: backgroundColour,
        border:     borderColour,
        shape:      (v: string) => shapeColour(v) || 'transparent'
    };

</script>

<ColourChoice {label} {value} {options} onchange={onpick} {ontype} swatch={(v) => (theme?.swatch && v === theme.value ? theme.swatch : SWATCH[kind](v))} />
