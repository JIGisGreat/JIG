<!-- One level's settings of a kind the window layers: an editor's view options
     (docs/editors/window/toolbar-and-sidebar.md#view-options), and the toolbar and sidebar's
     Overlap and Sides (docs/editors/window/toolbar-and-sidebar.md#overlap-and-sides). Preferences
     gives the level at the bottom (switches and selects); a level over it, an area's Editor
     Settings or one kind over All Editors, offers the one under it first, showing what it gives, as
     `BackgroundFields` does; a number shows its own or what it follows, with a button back to that
     once it's set. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import Select from '#lib/components/Select.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import type { ViewOption, ViewValues } from './editors.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        options:  ViewOption[];
        /** This level's own settings. */
        value:    Partial<ViewValues>;
        /** What the level under it gives; for the bottom level, its settings. */
        under:    ViewValues;
        /** The level under it, by name ("Preferences", "All Editors"); none for the bottom. */
        inherit?: string;
        /** Dense, for a sidebar; Preferences, a page-wide form, has the regular controls. */
        compact?: boolean;
        onchange: (next: Partial<ViewValues>) => void;
    }

    let { options, value, under, inherit, compact = true, onchange }: Props = $props();

    const SAME = 'inherit';

    function set(key: string, to: boolean | string | number | undefined) {
        const next = { ...value };
        if (to === undefined) delete next[key];
        else next[key] = to;
        onchange(next);
    }

    /** A choice's words, or a switch's. */
    function words(o: ViewOption, v: boolean | string | number): string {
        if (typeof v === 'boolean') return v ? (o.on ?? t('On')) : (o.off ?? t('Off'));
        if (typeof v === 'number') return String(v);
        return o.choices?.find((c) => c.value === v)?.label ?? v;
    }

    function choices(o: ViewOption): { value: string; label: string }[] {
        return o.choices ?? [{ value: 'on', label: words(o, true) }, { value: 'off', label: words(o, false) }];
    }

    /** A switch's value as a choice, and back. */
    const as_choice = (v: boolean | string | number) => (typeof v === 'boolean' ? (v ? 'on' : 'off') : String(v));
    const from_choice = (o: ViewOption, c: string) => (typeof o.default === 'boolean' ? c === 'on' : c);

</script>

<div class="vf" class:is-regular={!compact}>
    {#each options.filter((o) => !o.needs || (value[o.needs] ?? under[o.needs]) === true) as o (o.key)}
        {#if typeof o.default === 'number'}
            <div class="vf-number" data-tooltip={o.tooltip}>
                <NumberField {compact} integer slider={o.slider} label={o.label} min={o.min} max={o.max} value={(value[o.key] ?? under[o.key]) as number} onchange={(v) => set(o.key, Math.round(v))} />
                {#if inherit && value[o.key] !== undefined}
                    <Button size="xs" compact variant="ghost" icon="lucide:rotate-ccw" tooltip={tip('Back to {level} ({value})', { level: inherit, value: words(o, under[o.key]) })} onclick={() => set(o.key, undefined)} />
                {/if}
            </div>
        {:else if inherit}
            <Select
                {compact}
                label={o.label}
                tooltip={o.tooltip}
                options={[{ value: SAME, label: t('{level} ({value})', { level: inherit, value: words(o, under[o.key]) }) }, ...choices(o)]}
                value={value[o.key] === undefined ? SAME : as_choice(value[o.key]!)}
                onchange={(c) => c && set(o.key, c.value === SAME ? undefined : from_choice(o, c.value))}
            />
        {:else if typeof o.default === 'boolean'}
            <div data-tooltip={o.tooltip}>
                <Switch {compact} label={o.switch_label ?? o.label} checked={(value[o.key] ?? under[o.key]) as boolean} onchange={(v) => set(o.key, v)} />
            </div>
        {:else}
            <Select
                {compact}
                label={o.label}
                tooltip={o.tooltip}
                options={choices(o)}
                value={(value[o.key] ?? under[o.key]) as string}
                onchange={(c) => c && set(o.key, c.value)}
            />
        {/if}
    {/each}
</div>

<style>

    .vf {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .vf.is-regular { gap: var(--space-sm); }

    .vf-number {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
    }

    .vf-number > :global(:first-child) { flex: 1; min-width: 0; }

</style>
