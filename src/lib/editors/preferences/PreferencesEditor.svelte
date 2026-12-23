<!-- Blender's Preferences: categories on the left, the chosen one's settings on the right.
     An editor type for any area, and also opened on its own from the top bar. A search over the
     categories finds settings on every page, as Blender's Properties editor does
     (docs/editors/preferences/layout.md#search). On a phone the categories are a list that opens
     into each page, with Back (docs/editors/preferences/layout.md#on-a-phone). -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import EditorBody from '#lib/app/EditorBody.svelte';
    import SidebarToggle from '#lib/app/SidebarToggle.svelte';
    import { tick, untrack, type Component } from 'svelte';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import { editorSettings, layout, space as area_space, type AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { sidebarHidden } from '#lib/app/region-fit.svelte.ts';
    import ModelDetails from './ModelDetails.svelte';
    import AccountPage from './AccountPage.svelte';
    import ConnectionsPage from './ConnectionsPage.svelte';
    import AiPage from './AiPage.svelte';
    import DatabasePage from './DatabasePage.svelte';
    import DefaultsPage from './DefaultsPage.svelte';
    import EnvironmentPage from './EnvironmentPage.svelte';
    import ImportsPage from './ImportsPage.svelte';
    import InterfacePage from './InterfacePage.svelte';
    import KeymapPage from './KeymapPage.svelte';
    import PathsPage from './PathsPage.svelte';
    import SaveLoadPage from './SaveLoadPage.svelte';
    import SystemPage from './SystemPage.svelte';
    import ThemesPage from './ThemesPage.svelte';
    import PrefPage from './PrefPage.svelte';
    import PrefNav from './PrefNav.svelte';
    import ProjectScope from './ProjectScope.svelte';
    import { scope } from './environment.svelte.ts';
    import { PREF_PAGES, resolvePref, tabOf, type Category } from './pages.ts';
    import { choose } from './project-scope.svelte.ts';
    import { place } from '#lib/app/project.svelte.ts';
    import { providePanels, type PanelSearch } from './PrefSection.svelte';

    import { preferences } from '#lib/state/preferences.svelte.ts';
    import { onPhone } from '#lib/app/phone/phone.svelte.ts';


    interface PrefsSpace extends Record<string, unknown> {
        category: Category;
        /** The panels closed, as `page/id` (PrefSection). */
        closed:   string[];
        /** Each page's inner tab shown, by page. */
        tabs?:    Record<string, string>;
        /** The model whose details are shown (ModelDetails). */
        model?:   string | null;
    }

    interface Props {
        /** The area it's shown in; none when opened on its own. */
        area?: AreaLeaf;
    }

    let { area }: Props = $props();

    // Opened on its own, it starts on Interface, or the page or section asked for, and keeps
    // each page's inner tab for the session (preferences.tabs).
    const own = $state<PrefsSpace>({ category: 'interface', closed: [], tabs: preferences.tabs });
    // svelte-ignore state_referenced_locally
    const space: PrefsSpace = area ? area_space<PrefsSpace>(area, 'preferences', () => ({ category: 'interface', closed: [], tabs: {} })) : own;
    // A page that has moved since it was left showing (Accounts, MCP) is shown where it went.
    untrack(() => {
        if (!PREF_PAGES.some((p) => p.id === space.category)) space.category = resolvePref(space.category)?.page ?? 'interface';
    });
    // The search is the editor's while it's open, as Blender's is, never saved.
    const search = $state<PanelSearch>({ query: '', found: {}, closed: [] });
    // The panel gone to last, highlighted briefly as it's shown.
    const flash = $state<{ key: string | null }>({ key: null });
    providePanels({ state: space, search, go: (target) => void go(target), showModel, flash });

    let body_el = $state<HTMLDivElement>();

    // On a phone the categories are the page until one is chosen, and Back returns to them.
    const phone = $derived(!!area && onPhone());
    let listing = $state(true);

    // ── A model's details (docs/editors/preferences/models.md#models) ───────────────
    // In an area, the sidebar's Model tab; opened on its own, or in an area too narrow to show
    // its sidebar, in place of the page, with Back, as an area taken over by another editor has,
    // and the page's scroll kept for it.
    const in_page = $derived(!area || !!sidebarHidden[area.id]);
    const inline = $derived(in_page && !!space.model);
    let kept_scroll = 0;

    async function showModel(name: string | null) {
        if (area && name) {
            const s = editorSettings(area);
            s.sidebar = true;
            s.open = false;
            s.docs = false;
        }
        if (!in_page) {
            space.model = name;
            return;
        }
        if (name && !space.model) kept_scroll = body_el?.scrollTop ?? 0;
        const was = space.model;
        space.model = name;
        await tick();
        if (body_el) body_el.scrollTop = name ? 0 : was ? kept_scroll : body_el.scrollTop;
    }

    let flash_timer: ReturnType<typeof setTimeout> | undefined;
    $effect(() => () => clearTimeout(flash_timer));

    /** Show a page, or a section on one: its tab shown, the panel opened, scrolled to and
        highlighted, as a link to it lands (docs/editors/preferences/layout.md#links). Old places go
        where they moved. While searching, the search ends first, as a found panel's place goes
        there. */
    async function go(target: string) {
        const at = resolvePref(target);
        if (!at) return;
        if (search.query) {
            before = null;
            search.query = '';
            search.closed = [];
        }
        // Shown in place of the page, a link shows the page rather than a model's details.
        if (in_page) space.model = null;
        space.category = at.page;
        listing = false;
        if (!at.section) return;
        const tab = tabOf(at.page, at.section);
        if (tab) {
            if (!space.tabs) space.tabs = {};
            space.tabs[at.page] = tab;
        }
        const key = `${at.page}/${at.section}`;
        space.closed = space.closed.filter((k) => k !== key);
        await tick();
        body_el?.querySelector(`[data-pref="${CSS.escape(key)}"]`)?.scrollIntoView({ block: 'start' });
        clearTimeout(flash_timer);
        flash.key = null;
        await tick();
        flash.key = key;
        flash_timer = setTimeout(() => (flash.key = null), 1600);
    }

    // Opened on its own at a page or section (Edit › Preferences, the palette, File › Restore
    // Defaults…), and again while it's open.
    $effect(() => {
        const target = preferences.category;
        if (area || !target) return;
        untrack(() => {
            preferences.category = null;
            void go(target);
        });
    });
    const searching = $derived(!!search.query.trim());

    const PAGES: Record<Category, Component> = {
        interface: InterfacePage, themes: ThemesPage, ai: AiPage, connections: ConnectionsPage, database: DatabasePage,
        environment: EnvironmentPage, save: SaveLoadPage, paths: PathsPage, defaults: DefaultsPage, imports: ImportsPage,
        keymap: KeymapPage, system: SystemPage, account: AccountPage
    };
    const CATEGORIES = PREF_PAGES.map((p) => ({ id: p.id, icon: p.icon, get label() { return p.label; }, page: PAGES[p.id] }));

    // The pages a project can override, which show the scope switch (docs/library/projects.md#settings).
    const SCOPED: Category[] = ['ai', 'environment'];

    const scoped = $derived(SCOPED.includes(space.category));

    // Those pages start on the window's project; on another page, Preferences' own again, as its
    // variables are shared with those pages.
    $effect(() => {
        const to = scoped ? place.project : null;
        untrack(() => {
            if (scope.project !== to) void choose(to);
        });
    });

    /** The pages with a panel that matches the search, worked out once as the panels say, rather
        than each page's question going through every panel again (E116). */
    const hit_pages = $derived(new Set(Object.entries(search.found).filter(([, hit]) => hit).map(([k]) => k.slice(0, k.indexOf('/')))));
    /** Whether a page has a panel that matches the search. */
    const hits = (page: Category) => hit_pages.has(page);

    let field = $state<HTMLDivElement>();

    /** Where the page was scrolled to when the search began, to come back to when it's cleared. */
    let before: { scroll: number } | null = null;

    /** A new query: every page is drawn and searched, and what matches shows in one scroll, under
        a heading per page. The page and tab shown don't change, so clearing it comes back to them,
        scrolled where they were (docs/editors/preferences/layout.md#search). */
    async function find(query: string) {
        const was = !!search.query.trim();
        if (query.trim() !== search.query.trim()) search.closed = [];
        search.query = query;
        const now = !!query.trim();
        if (now && !was) {
            before = { scroll: body_el?.scrollTop ?? 0 };
            if (body_el) body_el.scrollTop = 0;
        } else if (!now && was) {
            const back = before;
            before = null;
            await tick();
            if (back && body_el) body_el.scrollTop = back.scroll;
        }
    }

    /** A category picked while searching: its heading in the results, or, with nothing on it that
        matches, the page itself, leaving the search. */
    function pick(c: Category) {
        if (searching && hits(c)) {
            if (inline) space.model = null;
            body_el?.querySelector(`[data-page="${c}"]`)?.scrollIntoView({ block: 'start' });
            return;
        }
        if (searching) void go(c);
        else space.category = c;
        listing = false;
        if (inline) space.model = null;
    }

    /** A page's heading in the results: the page, at the first panel on it that matches. */
    function goToFound(c: Category) {
        const first = body_el?.querySelector<HTMLElement>(`[data-page="${c}"] [data-pref]:not([hidden])`);
        void go(first?.dataset.pref ?? c);
    }

    /** Ctrl+F searches, Alt+F clears, as in Blender's Properties editor: over this area, or
        anywhere while it's open on its own. */
    function keydown(e: KeyboardEvent) {
        if (area && layout.hovered !== area.id) return;
        if (e.key.toLowerCase() !== 'f' || e.shiftKey) return;
        if (e.ctrlKey && !e.altKey) {
            e.preventDefault();
            field?.querySelector('input')?.focus();
        } else if (e.altKey && !e.ctrlKey) {
            e.preventDefault();
            void find('');
        }
    }

</script>

<svelte:window onkeydown={keydown} />

{#snippet body()}
<div class="pe" class:is-phone={phone}>
    {#if !phone || listing}
        <PrefNav bind:field categories={CATEGORIES} active={space.category} dim={(c) => searching && !hits(c)} query={search.query} onfind={find} onpick={pick} {phone} list={!phone || !searching} />
    {/if}

    <div class="pe-body nowheel" role="tabpanel" bind:this={body_el} hidden={phone && listing && !searching}>
        {#if inline && space.model}
            <div class="pe-detail">
                <div class="pe-back">
                    <Button size="xs" compact icon="lucide:arrow-left" tooltip={tip('Back to {place}', { place: t('Models') })} onclick={() => showModel(null)}>{t('Back')}</Button>
                </div>
                <ModelDetails name={space.model} inline onclose={() => showModel(null)} />
            </div>
        {/if}
        {#if searching && !inline && !CATEGORIES.some((c) => hits(c.id))}
            <div class="pe-none">{t('Nothing matches “{query}”.', { query: search.query.trim() })}</div>
        {/if}
        <!-- Searching draws every page, to search them, and shows each that has something under
             its heading; otherwise only the one chosen. -->
        <div class="pe-pages">
        {#each CATEGORIES as c (c.id)}
            {#if c.id === space.category || searching}
                <div class="pe-page" data-page={c.id} hidden={inline || (searching ? !hits(c.id) : c.id !== space.category)}>
                    {#if searching}
                        <div class="pe-head">
                            <Button variant="ghost" size="sm" icon={c.icon} tooltip={tip('Go to {place}', { place: c.label })} onclick={() => goToFound(c.id)}>{c.label}</Button>
                        </div>
                    {:else if SCOPED.includes(c.id)}<ProjectScope />{/if}
                    <PrefPage page={c.id}><c.page /></PrefPage>
                </div>
            {/if}
        {/each}
        </div>
    </div>
</div>
{/snippet}

{#snippet modelPanel()}
    {#if space.model && !inline}<ModelDetails name={space.model} onclose={() => showModel(null)} />{/if}
{/snippet}

{#if area}
    <AreaHeader {area}>
        {#snippet left()}
            {#if phone && !listing && !searching}
                <Button size="xs" compact icon="lucide:arrow-left" tooltip={tip('Back to {place}', { place: t('Preferences') })} onclick={() => (listing = true)}>{t('Back')}</Button>
            {/if}
        {/snippet}
        {#snippet centre()}
            {#if phone}
                <div class="pe-title">{listing || searching ? t('Preferences') : CATEGORIES.find((c) => c.id === space.category)?.label}</div>
            {/if}
        {/snippet}
        {#snippet right()}
            <SidebarToggle {area} />
        {/snippet}
    </AreaHeader>
    <EditorBody {area} tabs={space.model ? [{ value: 'model', label: t('Model'), icon: 'lucide:brain' }] : []} panel={modelPanel} width="19rem">{@render body()}</EditorBody>
{:else}
    {@render body()}
{/if}

<style>

    .pe {
        display:   flex;
        flex:      1;
        min-height: 0;
        min-width: 0;
        font-size: var(--font-size-xs);
    }

    /* On a phone: the categories, or the page, the screen's width. */
    .pe.is-phone { flex-direction: column; }
    .pe.is-phone .pe-body { padding: var(--space-sm); }
    .pe-title { font-weight: var(--font-weight-semibold); }

    /* A model's details, in place of the page: as wide as a page's cards. */
    .pe-detail {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-md);
        max-width:      40rem;
    }

    .pe-back { display: flex; }

    .pe-none {
        padding:    var(--space-md) 0;
        color:      var(--colour-text-tertiary);
    }

    /* Each page's found panels under its heading, a little apart from the page before. */
    .pe-pages {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-lg);
    }

    .pe-page { scroll-margin-top: var(--space-md); }

    /* A page's heading in the results, a button to the page, its start in line with the cards. */
    .pe-head {
        display:       flex;
        margin-bottom: var(--space-sm);
        margin-inline-start: calc(-1 * var(--space-xs));
    }

    .pe-body {
        flex:       1;
        min-width:  0;
        overflow-y: auto;
        padding:    var(--space-md) var(--space-lg);
    }

    /* Room to scroll the last setting up to the middle, rather than leave it at the bottom. */
    .pe-body::after {
        content: '';
        display: block;
        height:  50%;
    }

</style>
