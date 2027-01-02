<!-- A Link's value (docs/editors/layout-editor/components/links.md#links): a web address typed, or a page
     of the site picked, kept by what it is (`page:<layout key>`, ./site-links.ts) so it follows the
     page when it moves. The pages are those of the layout's site (../sites/page-links.ts); one
     picked that isn't published now is marked, as it links nowhere until it is. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import MenuButton, { type MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import Select, { type SelectOption } from '#lib/components/Select.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { pageChoices } from '../sites/page-links.ts';
    import { loadSites, sites } from '../sites/sites.svelte.ts';
    import { findLayout } from './layouts.svelte.ts';
    import { isTarget } from './site-links.ts';

    interface Props {
        /** The layout it's in, whose site's pages are offered. */
        layout:  string;
        label:   string;
        /** Its label left out of the field, read out only, where space is short (a list's row). */
        bare?:   boolean;
        value:   string;
        /** Typed, settling before it's kept. */
        ontype:  (v: string) => void;
        /** Picked, kept at once. */
        onpick:  (v: string) => void;
    }

    let { layout, label, bare = false, value, ontype, onpick }: Props = $props();

    /** Which kind is being set: what's kept, unless the other was chosen just now. */
    let chosen = $state<'web' | 'page' | null>(null);
    const mode = $derived(chosen ?? (isTarget(value) ? 'page' : 'web'));

    $effect(() => void (mode === 'page' && !sites.loaded && loadSites()));

    const pages = $derived(mode === 'page' ? pageChoices(layout, sites.list, (where) => t('Draft, {where}', { where })) : []);
    /** What's kept, if it's a page not published now: offered, marked, so it shows. */
    const missing = $derived<SelectOption | null>(
        mode === 'page' && isTarget(value) && sites.loaded && !pages.some((o) => o.value === value)
            ? { value, label: t('{name} (not published)', { name: findLayout(value.replace(/^page:/, ''))?.name ?? value }), icon: 'lucide:triangle-alert', icon_colour: 'var(--colour-warning)' }
            : null
    );
    const options = $derived(missing ? [missing, ...pages] : pages);

    /** The two kinds of link, the one it is checked: one small button, so the field keeps the row. */
    const kinds = (): MenuButtonItem[] => [
        { id: 'web', label: t('Web Address'), icon: 'lucide:globe', checked: mode === 'web', onclick: () => (chosen = 'web') },
        { id: 'page', label: t('A Page of This Site'), icon: 'lucide:file-text', checked: mode === 'page', onclick: () => (chosen = 'page') }
    ];

    const stop = (e: KeyboardEvent) => e.stopPropagation();

</script>

<div class="lf">
    <div class="lf-kind">
        <MenuButton size="xs" compact icon={mode === 'page' ? 'lucide:file-text' : 'lucide:globe'} aria_label={t('{name} goes to', { name: label })}
            tooltip={mode === 'page' ? tip('A page of this site: choose a web address instead') : tip('A web address: choose a page of this site instead')} heading={t('{name} goes to', { name: label })} items={kinds} />
    </div>
    <div class="lf-field" data-tooltip={missing ? tip('Not published: it links nowhere until it is') : undefined}>
        {#if mode === 'page'}
            <Select
                compact
                label={bare ? undefined : label}
                aria_label={bare ? label : undefined}
                {options}
                value={isTarget(value) ? value : ''}
                placeholder={sites.loaded && !pages.length ? t('No page is published') : t('Choose…')}
                onchange={(o) => o && onpick(o.value)}
            />
        {:else}
            <TextField compact label={bare ? undefined : label} aria_label={bare ? label : undefined} value={isTarget(value) ? '' : value} placeholder={t('https://…')} oninput={(e) => ontype((e.currentTarget as HTMLInputElement).value)} onkeydown={stop} />
        {/if}
    </div>
</div>

<style>

    .lf {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
        min-width:   0;
    }

    .lf-kind  { flex: none; }
    .lf-field { flex: 1; min-width: 0; }

</style>
