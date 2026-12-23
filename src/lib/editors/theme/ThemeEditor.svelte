<!-- The Theme Editor (docs/editors/theme-editor.md), editor type `theme`, after Blender's
     Preferences › Themes: the theme in its header, the design system's components drawn in it in
     the body, on the side picked, and what it sets in the sidebar, each change an undo step. -->
<script lang="ts">

    import { onDestroy } from 'svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import EditorSidebar from '#lib/app/EditorSidebar.svelte';
    import { appearance } from '#lib/app/appearance.svelte.ts';
    import { areaMenu } from '#lib/app/area-menu.ts';
    import { kindOf } from '#lib/app/kinds.ts';
    import { isWidgetArea, layout, type AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { typing } from '#lib/app/undo.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import DataBlockSelector from '#lib/components/DataBlockSelector.svelte';
    import { cataloguedBrowser } from '#lib/app/browser-entries.ts';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import SegmentedControl from '#lib/components/SegmentedControl.svelte';
    import ThemeFields from './ThemeFields.svelte';
    import ThemeGallery from './ThemeGallery.svelte';
    import { deleteUsed } from '../sites/site-uses.ts';
    import { createTheme, deleteTheme, duplicateTheme, loadThemes, themes, updateTheme } from './themes.svelte.ts';
    import { DEFAULT_THEME, ThemeView, type Side } from './theme-view.svelte.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const view = new ThemeView(area);

    void loadThemes();
    onDestroy(() => void view.flush());

    const shown = $derived(view.theme);
    const style = $derived(view.style());
    let gallery = $state<HTMLElement>();

    // The swatches and the contrast warnings read the colours as the gallery draws them.
    $effect(() => {
        void style;
        if (gallery) view.resolve(gallery);
    });

    async function show(key: string) {
        await view.flush();
        view.space.theme = key;
    }

    async function add() {
        const made = await createTheme();
        if (made) await show(made.key);
    }

    async function duplicate() {
        if (!shown) return;
        await view.flush();
        const made = await duplicateTheme(shown);
        if (made) await show(made.key);
    }

    async function remove() {
        if (!shown || shown.built_in) return;
        await view.flush();
        const x = shown;
        if (await deleteUsed([x.key], x.name, t('Delete Theme'), (first) => deleteTheme(x, first))) view.space.theme = null;
    }

    function rename(name: string) {
        if (shown && !shown.built_in) void updateTheme(shown, { name }, t('Rename Theme'));
    }

    function use() {
        if (shown) appearance.theme_id = shown.id === DEFAULT_THEME ? null : shown.id;
    }

    function side(s: Side | null) {
        view.space.side = s;
    }

    // ── Menus ────────────────────────────────────────────────────────────────

    const browse_menu = () => cataloguedBrowser(themes.list, {
        icon: () => kindOf('theme').icon,
        hint: (x) => (x.built_in ? t('built in') : undefined),
        shown: shown?.key,
        show: (x) => void show(x.key),
        create: [{ id: 'new', label: t('New Theme'), icon: 'lucide:plus', description: tip('One setting nothing yet: JIG Default’s look, to change'), onclick: () => void add() }]
    });

    const theme_items = (): MenuButtonItem[] => [
        { id: 'new', label: t('New Theme'), icon: 'lucide:plus', onclick: () => void add() },
        { id: 'duplicate', label: t('Duplicate Theme'), icon: 'lucide:copy', disabled: !shown, onclick: () => void duplicate() },
        { id: 'use', label: t('Use for the Window'), icon: 'lucide:app-window', separator: true, checked: view.inWindow, disabled: !shown, onclick: use },
        { id: 'delete', label: t('Delete Theme'), icon: 'lucide:trash-2', separator: true, disabled: !shown || shown.built_in, onclick: () => void remove() }
    ];

    const view_items = (): MenuButtonItem[] => [
        { id: 'window', label: t('The Window’s Side'), checked: view.space.side === null, onclick: () => side(null) },
        { id: 'light', label: t('Light'), checked: view.space.side === 'light', onclick: () => side('light') },
        { id: 'dark', label: t('Dark'), checked: view.space.side === 'dark', onclick: () => side('dark') },
        { id: 'sidebar', label: t('Sidebar'), keys: t('N', null, 'key'), separator: true, checked: view.space.sidebar, onclick: () => (view.space.sidebar = !view.space.sidebar) },
        ...(isWidgetArea(area.id) ? [] : [{ id: 'area', label: t('Area'), separator: true, children: areaMenu(area.id) }])
    ];

    const menus = () => [
        { id: 'theme', label: t('Theme'), items: theme_items },
        { id: 'view', label: t('View'), items: view_items }
    ];

    function keydown(e: KeyboardEvent) {
        if (layout.hovered !== area.id || typing(e) || e.altKey || e.shiftKey || e.ctrlKey || e.metaKey) return;
        if (e.key.toLowerCase() !== 'n') return;
        view.space.sidebar = !view.space.sidebar;
        e.preventDefault();
    }

</script>

<svelte:window onkeydown={keydown} />

<AreaHeader {area} {menus}>
    {#snippet centre()}
        <DataBlockSelector
            icon={kindOf('theme').icon}
            noun={t('theme')}
            heading={t('Themes')}
            browser={browse_menu}
            onbrowse={() => void loadThemes()}
            name={shown?.name}
            onrename={shown && !shown.built_in ? rename : undefined}
            tooltip={shown ? shown.description || shown.name : undefined}
        />
    {/snippet}
    {#snippet right()}
        {#if shown?.built_in}
            <Button size="xs" compact variant="outline" icon="lucide:copy" tooltip={tip('JIG’s own themes are read only: a copy to change, shown here')} onclick={() => void duplicate()}>{t('Duplicate')}</Button>
        {/if}
        <SegmentedControl compact icon_only aria_label={t('Side')} value={view.side}
            options={[{ value: 'light', label: t('Light'), icon: 'lucide:sun' }, { value: 'dark', label: t('Dark'), icon: 'lucide:moon' }]}
            onchange={(v) => side(v as Side)} />
        <HeaderToggles
            sidebar={{ shown: view.space.sidebar, onclick: () => (view.space.sidebar = !view.space.sidebar), tooltip: tip('Sidebar: what the theme sets ({key})', { key: t('N', null, 'key') }) }}
        />
    {/snippet}
</AreaHeader>

<div class="te">
    <div class="te-main">
        {#if shown}
            <ThemeGallery {style} side={view.side} bind:element={gallery} picked={view.picked?.group} onpick={(k) => view.pick(k)} />
        {:else}
            <div class="te-empty">
                <div>{themes.loaded ? t('That theme is gone. Choose another in the header.') : t('Loading themes…')}</div>
                <Button size="sm" variant="outline" icon="lucide:plus" onclick={() => void add()}>{t('New Theme')}</Button>
            </div>
        {/if}
    </div>

    {#if view.space.sidebar}
        <EditorSidebar
            {area}
            tabs={shown ? [{ value: 'theme', label: t('Theme'), icon: 'lucide:palette' }] : []}
            tab="theme"
            width="23rem"
            onclose={() => (view.space.sidebar = false)}
        >
            {#if shown}
                <ThemeFields {view} onduplicate={() => void duplicate()} />
            {:else}
                <div class="esb-empty">{t('No theme shown.')}</div>
            {/if}
        </EditorSidebar>
    {/if}
</div>

<style>

    .te {
        display:    flex;
        flex:       1;
        min-height: 0;
        overflow:   hidden;
    }

    .te-main {
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-width:      0;
        min-height:     0;
    }

    .te-empty {
        display:         flex;
        flex-direction:  column;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-sm);
        height:          100%;
        color:           var(--colour-text-secondary);
        font-size:       var(--font-size-xs);
    }

</style>
