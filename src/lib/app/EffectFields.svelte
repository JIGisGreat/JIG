<!-- One layer's settings (docs/editors/window/backgrounds.md#effect-settings), under its row in the
     stack: its colour (the theme's primary or accent, or the user's own), opacity, and what else
     the effect has (size, direction, the grid's pulses, the dots' twinkle, rain's speed, amount and
     splatter, the particles' random sizes, pointer, its strength and lines, the falling code's
     characters and text, the snow's wind, and whether grain moves and scanlines roll). What this
     level leaves unset shows as the level under it gives it. -->
<script lang="ts">

    import CheckboxGroup from '#lib/components/CheckboxGroup.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import Select from '#lib/components/Select.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import {
        AMOUNTS, CHARACTERS, DIRECTIONS, MAX_TEXT, EFFECT_FIELDS, POINTERS, PULSES, SIZES, SPEEDS, TWINKLES, WINDS,
        type EffectName, type EffectSettings
    } from './appearance.svelte.ts';
    import ThemeColourField from './ThemeColourField.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        effect:   EffectName;
        /** The layer's own settings. */
        value:    EffectSettings;
        /** What the layer it follows gives, defaults included. */
        under:    Required<EffectSettings>;
        /** Side panels; a page-wide form leaves it off (labels above). */
        compact?: boolean;
        onchange: (next: EffectSettings) => void;
    }

    let { effect, value, under, compact = true, onchange }: Props = $props();

    const shown = $derived({ ...under, ...value });
    const has = (k: keyof EffectSettings) => EFFECT_FIELDS[effect].includes(k);

    const SIZE_LABELS: Record<string, () => string> = { sm: () => t('Small'), md: () => t('Medium'), lg: () => t('Large') };
    /** Speeds', amounts', pulses' and twinkles' names. */
    const LEVELS: Record<string, () => string> = {
        slow: () => t('Slow'), normal: () => t('Normal'), fast: () => t('Fast'), sparse: () => t('Sparse'), dense: () => t('Dense'),
        off: () => t('Off'), few: () => t('Few'), many: () => t('Many'), some: () => t('Some'), lots: () => t('Lots'),
        none: () => t('None'), attract: () => t('Attract'), repel: () => t('Repel')
    };
    const WIND_LABELS: Record<string, () => string> = { none: () => t('None'), left: () => t('← Left'), right: () => t('Right →') };
    const CHARACTER_LABELS: Record<string, () => string> = {
        digits: () => t('Digits'), letters: () => t('Letters'), symbols: () => t('Symbols'), icons: () => t('Icons'), text: () => t('Custom Text')
    };
    // The last one checked can't be unchecked, so something always falls.
    const characters = $derived(CHARACTERS.map((c) => ({
        value: c, label: CHARACTER_LABELS[c](), disabled: shown.characters.length === 1 && shown.characters[0] === c
    })));
    const level = (s: string) => LEVELS[s]?.() ?? s;
    const ARROWS: Record<string, () => string> = {
        0: () => t('↑ Up'), 45: () => t('↗ Up right'), 90: () => t('→ Right'), 135: () => t('↘ Down right'),
        180: () => t('↓ Down'), 225: () => t('↙ Down left'), 270: () => t('← Left'), 315: () => t('↖ Up left')
    };

    function set(changes: EffectSettings) {
        const next: EffectSettings = { ...value, ...changes };
        for (const k of Object.keys(next) as (keyof EffectSettings)[]) if (next[k] === undefined) delete next[k];
        onchange(next);
    }

</script>

<div class="ef" class:is-regular={!compact}>
    <ThemeColourField {compact} value={shown.colour} onchange={(colour) => set({ colour })} />
    <NumberField {compact} slider integer label={t('Opacity (%)')} min={0} max={100} value={shown.opacity} onchange={(v) => set({ opacity: Math.round(v) })} />
    {#if has('size')}
        <Select {compact} label={t('Size')} options={SIZES.map((s) => ({ value: s, label: SIZE_LABELS[s]() }))} value={shown.size} onchange={(o) => o && set({ size: o.value as EffectSettings['size'] })} />
    {/if}
    {#if has('varied')}
        <Switch {compact} label={t('Random Sizes')} checked={shown.varied} onchange={(v) => set({ varied: v })} />
    {/if}
    {#if has('direction')}
        <Select {compact} label={t('Direction')} tooltip={tip('Where the gradient fades toward')} options={DIRECTIONS.map((d) => ({ value: d, label: ARROWS[d]() }))} value={shown.direction} onchange={(o) => o && set({ direction: o.value as EffectSettings['direction'] })} />
    {/if}
    {#if has('pulses')}
        <Select {compact} label={t('Pulses')} tooltip={tip('Light travelling along the lines')} options={PULSES.map((s) => ({ value: s, label: level(s) }))} value={shown.pulses} onchange={(o) => o && set({ pulses: o.value as EffectSettings['pulses'] })} />
    {/if}
    {#if has('twinkle')}
        <Select {compact} label={t('Twinkle')} tooltip={tip('Dots growing and fading at random')} options={TWINKLES.map((s) => ({ value: s, label: level(s) }))} value={shown.twinkle} onchange={(o) => o && set({ twinkle: o.value as EffectSettings['twinkle'] })} />
    {/if}
    {#if has('speed')}
        <Select {compact} label={t('Speed')} options={SPEEDS.map((s) => ({ value: s, label: level(s) }))} value={shown.speed} onchange={(o) => o && set({ speed: o.value as EffectSettings['speed'] })} />
    {/if}
    {#if has('amount')}
        <Select {compact} label={t('Amount')} options={AMOUNTS.map((s) => ({ value: s, label: level(s) }))} value={shown.amount} onchange={(o) => o && set({ amount: o.value as EffectSettings['amount'] })} />
    {/if}
    {#if has('splatter')}
        <Switch {compact} label={t('Splatter')} checked={shown.splatter} onchange={(v) => set({ splatter: v })} />
    {/if}
    {#if has('pointer')}
        <Select {compact} label={t('Pointer')} tooltip={tip('What the particles do while the pointer is over the area')} options={POINTERS.map((s) => ({ value: s, label: level(s) }))} value={shown.pointer} onchange={(o) => o && set({ pointer: o.value as EffectSettings['pointer'] })} />
    {/if}
    {#if has('strength') && shown.pointer !== 'none'}
        <NumberField {compact} slider integer label={t('Strength (%)')} min={0} max={100} value={shown.strength} onchange={(v) => set({ strength: Math.round(v) })} />
    {/if}
    {#if has('characters')}
        <CheckboxGroup {compact} label={t('Characters')} items={characters} value={shown.characters} onchange={(v) => v.length && set({ characters: CHARACTERS.filter((c) => v.includes(c)) })} />
    {/if}
    {#if has('text') && shown.characters.includes('text')}
        <TextField {compact} label={t('Text')} value={shown.text} maxlength={MAX_TEXT} oninput={(e) => set({ text: (e.currentTarget as HTMLInputElement).value.slice(0, MAX_TEXT) })} />
    {/if}
    {#if has('wind')}
        <Select {compact} label={t('Wind')} tooltip={tip('Which way the wind blows the snow')} options={WINDS.map((s) => ({ value: s, label: WIND_LABELS[s]() }))} value={shown.wind} onchange={(o) => o && set({ wind: o.value as EffectSettings['wind'] })} />
    {/if}
    {#if has('moving')}
        <Switch {compact} label={effect === 'scanlines' ? t('Rolling') : t('Moving')} checked={shown.moving} onchange={(v) => set({ moving: v })} />
    {/if}
    {#if has('lines')}
        <Switch {compact} label={t('Lines')} checked={shown.lines} onchange={(v) => set({ lines: v })} />
    {/if}
</div>

<style>

    .ef {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .is-regular { gap: var(--space-sm); }

</style>
