<script lang="ts" module>

    import IconifyIcon, { addCollection, buildIcon, getIcon } from '@iconify/svelte';
    import type { IconifyJSON } from '@iconify/types';
    import lucideData from '@iconify-json/lucide/icons.json' with { type: 'json' };
    import stashData from '@iconify-json/stash/icons.json' with { type: 'json' };

    // Once, when the module loads: each call parses the whole set, which took most of the
    // time to draw a list of icons when every Icon did it.
    addCollection(lucideData as IconifyJSON);
    addCollection(stashData as IconifyJSON);

    const SETS = { lucide: lucideData, stash: stashData } as const;

    /** Icons that point along the line, mirrored under a language written right to left
        (docs/architecture/i18n/language.md#right-to-left): arrows, chevrons, a panel's side, undo
        and reply. A media control (play, skip) points as tape runs, and isn't. */
    const MIRRORED = /^lucide:(chevrons?-(left|right)|(circle-|square-|big-)?arrow-(big-)?(left|right)|move-(left|right)|panel-(left|right)(-[a-z]+)?|(undo|redo)(-[a-z0-9]+)?|reply(-all)?|forward|message-square-reply|indent-(increase|decrease)|log-(in|out)|send(-horizontal)?|corner-[a-z]+-(left|right))$/;

    /** Every icon of a set loaded here, as Iconify names, its old names (aliases) left out. */
    export function iconNames(prefix: keyof typeof SETS): string[] {
        return Object.keys(SETS[prefix].icons).map((n) => `${prefix}:${n}`);
    }

    interface Built {
        viewBox: string;
        body:    string;
    }

    /** Each icon's SVG, built once and drawn by every Icon showing it. Null for one that isn't
        loaded (another set, which Iconify fetches) or that has ids of its own, which Iconify
        makes unique per copy: those are drawn by Iconify's component. */
    const built = new Map<string, Built | null>();

    function build(icon: string, flip: string | undefined, rotate: number | undefined): Built | null {
        const key = `${icon}|${flip ?? ''}|${rotate ?? 0}`;
        let found = built.get(key);
        if (found === undefined) {
            const data = getIcon(icon);
            const svg = data && !data.body.includes('id=')
                ? buildIcon(data, {
                    width: '1em',
                    height: '1em',
                    hFlip: !!flip?.includes('horizontal'),
                    vFlip: !!flip?.includes('vertical'),
                    rotate: rotate ?? 0,
                })
                : null;
            found = svg ? { viewBox: svg.attributes.viewBox, body: svg.body } : null;
            // An icon that isn't loaded yet may be later, so only remember the built ones.
            if (found) built.set(key, found);
        }
        return found;
    }

    /** A loaded icon as an SVG document of its own in one colour, for drawing on a canvas, or
        null for one that isn't loaded. */
    export function iconDocument(icon: string, colour: string): string | null {
        const b = build(icon, undefined, undefined);
        return b && `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${b.viewBox}" width="64" height="64">${b.body.replaceAll('currentColor', colour)}</svg>`;
    }

</script>

<script lang="ts">

    interface Props {
        icon:    string;
        size?:   string;
        colour?: string;
        flip?:   'horizontal' | 'vertical' | 'horizontal,vertical';
        rotate?: 0 | 1 | 2 | 3;
        inline?: boolean;
    }

    let {
        icon,
        size   = 'var(--space-md)',
        colour = 'var(--colour-text-primary)',
        flip,
        rotate,
        inline = false,
    }: Props = $props();

    const svg = $derived(build(icon, flip, rotate));
    const mirrored = $derived(MIRRORED.test(icon));

</script>

{#if svg}
    <svg
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
        role="img"
        width={size}
        height={size}
        viewBox={svg.viewBox}
        class:icon-mirrored={mirrored}
        style="{inline ? 'vertical-align: -0.125em; ' : ''}color: {colour};"
    >{@html svg.body}</svg>
{:else}
    <IconifyIcon
        icon={icon}
        width={size}
        height={size}
        color={colour}
        {flip}
        {rotate}
        {inline}
    />
{/if}

<style>

    .icon-mirrored:dir(rtl) { transform: scaleX(-1); }

</style>
