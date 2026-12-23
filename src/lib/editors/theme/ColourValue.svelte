<!-- One colour of a theme, on the side shown (docs/editors/theme-editor.md#the-sidebar): a shade of a
     role's palette or of any palette, at an opacity, or any colour of the user's own, the swatch
     beside it as the gallery draws it; a kind of control's may follow one of the theme's other
     colours instead (docs/library/themes.md#controls). A text colour that lacks contrast with its
     background says so. What's set is marked, with a reset to JIG Default's. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import ColourPicker from '#lib/components/ColourPicker.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import Select from '#lib/components/Select.svelte';
    import { paletteName } from '#lib/app/appearance.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { isHex } from '#lib/utils/css_colour.ts';
    import { isWidgetColour } from './theme-css.ts';
    import { COLOUR_GROUPS, ROLES, type ThemeField } from './theme-fields.ts';
    import { SHADES, stepsOf } from './theme-keys.ts';
    import type { ThemeView } from './theme-view.svelte.ts';

    interface Props {
        view:  ThemeView;
        field: ThemeField;
    }

    let { view, field }: Props = $props();

    const section = $derived(view.side);
    const set = $derived(view.value(section, field.key) as string | undefined);
    const value = $derived(set ?? view.fallback(field.key));
    const label = $derived(field.label());

    const SHADE = /^([a-z]+)-(\d{1,4})(?:\/(\d{1,3}))?$/;
    const parts = $derived.by(() => {
        const m = value.match(SHADE);
        return m ? { palette: m[1], step: Number(m[2]), opacity: m[3] === undefined ? 100 : Number(m[3]) } : null;
    });
    const own = $derived(isHex(value));

    // A kind of control's colour following another: `@bg-surface`, at an opacity too.
    const FOLLOWS = /^@([a-z][a-z0-9-]*)(?:\/(\d{1,3}))?$/;
    const widget = $derived(isWidgetColour(field.key));
    const follows = $derived.by(() => {
        const m = value.match(FOLLOWS);
        return m ? { colour: m[1], opacity: m[2] === undefined ? 100 : Number(m[2]) } : null;
    });
    const BASE = COLOUR_GROUPS.flatMap((g) => g.fields);
    const followed = $derived(BASE.map((b) => ({ value: b.key, label: b.label(), icon: 'lucide:circle', icon_colour: view.resolved[b.key]?.slice(0, 7) })));
    const follow = (colour: string, opacity: number) => `@${colour}${opacity < 100 ? `/${Math.round(opacity)}` : ''}`;

    const roles = new Set(ROLES.map((r) => r.key));
    const palettes = $derived([
        ...ROLES.map((r) => ({ value: r.key, label: r.label(), description: tip('The theme’s own: follows the palette picked for it'), icon: 'lucide:circle', icon_colour: view.resolved[`role:${r.key}`]?.slice(0, 7) })),
        ...SHADES.filter((p) => !roles.has(p)).map((p) => ({ value: p, label: paletteName(p), icon: 'lucide:circle', icon_colour: `var(--primitive-${p}-500)` })),
        { value: 'own', label: t('Custom'), description: tip('Any colour of your own') },
        ...(widget ? [{ value: 'follow', label: t('Theme Colour'), description: tip('One of the theme’s colours, followed as it changes') }] : [])
    ]);

    const swatch = $derived(view.resolved[field.key] ?? 'transparent');
    const ratio = $derived(field.on ? view.contrast(field.key, field.on) : null);
    const weak = $derived(ratio !== null && field.needs !== undefined && ratio < field.needs - 0.005);

    const shade = (palette: string, step: number, opacity: number) =>
        `${palette}-${step}${opacity < 100 ? `/${Math.round(opacity)}` : ''}`;

    function put(v: string) {
        view.set(section, field.key, v, label);
    }

    function pick_palette(p: string) {
        if (p === 'own') return put(swatch.slice(0, 7).toUpperCase());
        if (p === 'follow') return put(follow('bg-surface', 100));
        const step = parts && stepsOf(p).includes(parts.step) ? parts.step : 500;
        put(shade(p, step, parts?.opacity ?? 100));
    }

</script>

<div class="cv" class:is-set={set !== undefined} data-key={field.key}>
    <div class="cv-head">
        <span class="cv-label">{label}</span>
        {#if weak && ratio !== null}
            <span class="cv-warn" role="img" aria-label={t('Low contrast')}
                data-tooltip={tip('{ratio}:1 with its background: text needs {needs}:1 to read', { ratio: ratio.toFixed(1), needs: field.needs ?? 4.5 })}>
                <Icon icon="lucide:triangle-alert" size="0.75rem" colour="var(--colour-feedback-warning)" />
                {ratio.toFixed(1)}
            </span>
        {/if}
        {#if set !== undefined}
            <Button size="xs" compact variant="ghost" icon="lucide:rotate-ccw" disabled={view.readonly}
                aria_label={t('Reset {what}', { what: label })} tooltip={tip('Back to JIG Default’s')}
                onclick={() => void view.reset(section, field.key, label)} />
        {/if}
    </div>
    <div class="cv-row">
        {#if view.readonly}
            <span class="cv-swatch" style:--cv-colour={swatch}></span>
        {:else}
            <ColourPicker compact value={swatch.slice(0, 9)} onchange={(c) => put(c.toUpperCase())}>
                {#snippet trigger()}
                    <span class="cv-swatch" style:--cv-colour={swatch} aria-label={t('Choose a colour of your own')} data-tooltip={tip('Choose a colour of your own')}></span>
                {/snippet}
            </ColourPicker>
        {/if}
        <div class="cv-palette">
            <Select compact aria_label={t('{what}: palette', { what: label })} disabled={view.readonly}
                options={palettes} value={own ? 'own' : follows ? 'follow' : (parts?.palette ?? 'own')}
                onchange={(o) => o && pick_palette(o.value)} />
        </div>
        {#if parts}
            <div class="cv-step">
                <Select compact aria_label={t('{what}: shade', { what: label })} disabled={view.readonly}
                    options={stepsOf(parts.palette).map((s) => ({ value: String(s), label: String(s) }))}
                    value={String(parts.step)}
                    onchange={(o) => o && put(shade(parts.palette, Number(o.value), parts.opacity))} />
            </div>
            <div class="cv-opacity" data-tooltip={tip('Opacity, %')}>
                <NumberField compact integer min={0} max={100} aria_label={t('{what}: opacity', { what: label })} disabled={view.readonly}
                    value={parts.opacity} onchange={(n) => put(shade(parts.palette, parts.step, n))} />
            </div>
        {:else if follows}
            <div class="cv-follow">
                <Select compact aria_label={t('{what}: colour followed', { what: label })} disabled={view.readonly}
                    options={followed} value={follows.colour}
                    onchange={(o) => o && put(follow(o.value, follows.opacity))} />
            </div>
            <div class="cv-opacity" data-tooltip={tip('Opacity, %')}>
                <NumberField compact integer min={0} max={100} aria_label={t('{what}: opacity', { what: label })} disabled={view.readonly}
                    value={follows.opacity} onchange={(n) => put(follow(follows.colour, n))} />
            </div>
        {:else}
            <span class="cv-hex">{value}</span>
        {/if}
    </div>
</div>

<style>

    .cv {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
    }

    .cv-head {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        min-height:  var(--control-compact-height, 1.5rem);
    }

    .cv-label {
        flex:        1;
        min-width:   0;
        font-size:   var(--font-size-xs);
        color:       var(--colour-text-secondary);
    }

    .cv.is-set .cv-label {
        color:       var(--colour-text-primary);
        font-weight: var(--font-weight-semibold);
    }

    .cv-warn {
        display:     inline-flex;
        align-items: center;
        gap:         var(--space-4xs);
        font-size:   var(--font-size-2xs);
        color:       var(--colour-feedback-warning-text);
    }

    .cv-row {
        display:     flex;
        flex-wrap:   wrap;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .cv-swatch {
        display:       block;
        width:         1.5rem;
        height:        1.5rem;
        border-radius: var(--radius-sm);
        border:        var(--border-width-sm) solid var(--colour-border-strong);
        background:    linear-gradient(var(--cv-colour), var(--cv-colour)),
                       repeating-conic-gradient(var(--colour-bg-surface) 0 25%, var(--colour-bg-base) 0 50%) 0 0 / 0.5rem 0.5rem;
    }

    .cv-palette { flex: 1 1 7rem;    min-width: 0; }
    .cv-step    { flex: 0 0 4.5rem; min-width: 0; }
    .cv-follow  { flex: 1 1 7rem;    min-width: 0; }
    .cv-opacity { flex: 0 0 3.5rem; min-width: 0; }

    .cv-hex {
        flex:        2;
        font-family: var(--font-family-mono);
        font-size:   var(--font-size-xs);
        color:       var(--colour-text-secondary);
    }

</style>
