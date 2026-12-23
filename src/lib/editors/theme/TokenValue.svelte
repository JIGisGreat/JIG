<!-- One token of a theme, the same on both sides (docs/editors/theme-editor.md#the-sidebar): a size or a
     ratio as a number, a font family as names separated by commas, a shadow as its offset, blur
     and spread in pixels. What's set is marked, with a reset to JIG Default's. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import MenuButton from '#lib/components/MenuButton.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import type { ThemeField } from './theme-fields.ts';
    import { DEFAULT_TOKENS } from './theme-keys.ts';
    import { fonts } from './fonts.svelte.ts';
    import type { ThemeView } from './theme-view.svelte.ts';

    interface Props {
        view:  ThemeView;
        field: ThemeField;
    }

    let { view, field }: Props = $props();

    const set = $derived(view.value('tokens', field.key));
    const value = $derived(set ?? DEFAULT_TOKENS[field.key]);
    const label = $derived(field.label());
    const kind = $derived(
        field.key.startsWith('font-family-') ? 'font' : field.key.startsWith('shadow-') ? 'shadow' : 'number'
    );

    const SHADOW = ['x', 'y', 'blur', 'spread'] as const;
    const shadow = $derived((value && typeof value === 'object' && !Array.isArray(value) ? value : {}) as Record<string, number>);
    const shadow_label = (k: string) => ({ x: t('X'), y: t('Y'), blur: t('Blur'), spread: t('Spread') })[k] ?? k;

    function put(v: unknown) {
        view.set('tokens', field.key, v, label);
    }

    // The fonts added to JIG, one picked put first in the family (docs/library/fonts.md).
    const names = $derived(Array.isArray(value) ? (value as string[]) : []);
    const added = () => fonts.list.length
        ? fonts.list.map((f) => ({ id: f.id, label: f.name, checked: names[0] === f.name, onclick: () => put([f.name, ...names.filter((n) => n !== f.name)]) }))
        : [{ id: 'none', label: t('No fonts added: add them in the Resource Manager'), disabled: true }];

    function families(e: Event) {
        const names = (e.currentTarget as HTMLInputElement).value.split(',').map((n) => n.trim()).filter(Boolean);
        if (names.length) put(names);
    }

    // The engine's bounds (`themes/values.py`): a base in rem, a factor, a kind's roundness, a
    // width in pixels.
    const BASES: Record<string, [number, number]> = { 'radius-base': [0, 4], 'space-base': [0.25, 4], 'font-size-base': [0.5, 2] };
    const bounds = $derived(BASES[field.key] ?? (field.key.endsWith('-factor') ? [1, 2] : field.key.endsWith('-roundness') ? [0, 4] : [0, 16]));

    // A ratio steps by thousandths, a size in rem by sixteenths, a roundness by tenths, pixels by
    // ones.
    const factor = $derived(field.key.endsWith('-factor'));
    const roundness = $derived(field.key.endsWith('-roundness'));
    const pixels = $derived(field.key.startsWith('border-width-'));

</script>

<div class="tv" class:is-set={set !== undefined} data-key={field.key}>
    <div class="tv-head">
        <span class="tv-label">{label}</span>
        {#if set !== undefined}
            <Button size="xs" compact variant="ghost" icon="lucide:rotate-ccw" disabled={view.readonly}
                aria_label={t('Reset {what}', { what: label })} tooltip={tip('Back to JIG Default’s')}
                onclick={() => void view.reset('tokens', field.key, label)} />
        {/if}
    </div>
    {#if kind === 'number'}
        <NumberField compact aria_label={label} disabled={view.readonly}
            value={Number(value)} min={bounds[0]} max={bounds[1]}
            step={factor ? 0.001 : pixels ? 1 : roundness ? 0.1 : 0.0625} precision={factor ? 3 : pixels ? 0 : roundness ? 2 : 4} integer={pixels}
            onchange={put} />
    {:else if kind === 'font'}
        <div class="tv-font">
            <TextField compact aria_label={label} disabled={view.readonly}
                value={names.join(', ')}
                onchange={families} />
            <MenuButton compact size="xs" icon="lucide:type" items={added} disabled={view.readonly}
                aria_label={t('Use an Added Font')} tooltip={tip('Put a font added to JIG first, the others after it as fallbacks')} />
        </div>
    {:else}
        <div class="tv-shadow">
            {#each SHADOW as k (k)}
                <NumberField compact integer min={k === 'blur' ? 0 : -64} max={k === 'blur' ? 128 : 64} aria_label={t('{label}: {value}', { label, value: shadow_label(k) })} disabled={view.readonly}
                    label={shadow_label(k)} value={shadow[k] ?? 0}
                    onchange={(n) => put({ ...shadow, [k]: n })} />
            {/each}
        </div>
    {/if}
</div>

<style>

    .tv {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
    }

    .tv-font {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
    }

    .tv-font > :global(:first-child) { flex: 1; min-width: 0; }

    .tv-head {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        min-height:  var(--control-compact-height, 1.5rem);
    }

    .tv-label {
        flex:      1;
        min-width: 0;
        font-size: var(--font-size-xs);
        color:     var(--colour-text-secondary);
    }

    .tv.is-set .tv-label {
        color:       var(--colour-text-primary);
        font-weight: var(--font-weight-semibold);
    }

    .tv-shadow {
        display:               grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap:                   var(--space-3xs);
    }

</style>
