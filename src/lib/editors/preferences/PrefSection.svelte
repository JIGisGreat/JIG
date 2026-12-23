<!-- A titled group of settings on a Preferences page: a panel in a card, open until closed, as
     Blender's are (docs/editors/preferences/layout.md#layout). Which are closed is kept with the
     Preferences that shows them, each by its page and its `id`, since the title is translated.
     While Preferences is searched, a panel shows only if something in it matches, opened
     (docs/editors/preferences/layout.md#search). -->
<script lang="ts" module>

    import { getContext, setContext } from 'svelte';

    /** What a Preferences editor keeps for its panels: the page shown, the panels closed on
        each, as `page/id`, and each page's inner tab shown (none kept: its first). */
    export interface PanelState {
        category: string;
        closed:   string[];
        tabs?:    Record<string, string>;
        /** The model whose details are shown (AI › Models), by its name in the store. */
        model?:   string | null;
    }

    /** Preferences' search: the query, the panels that match it (`page/id`), and those closed
        by hand while it's searched, which the search alone keeps. */
    export interface PanelSearch {
        query:  string;
        found:  Record<string, boolean>;
        closed: string[];
    }

    /** What a page's parts get from the Preferences around them: its state and search, and
        going to another page or section (`page` or `page/section`), as a link there does. */
    export interface Panels {
        state:  PanelState;
        search: PanelSearch;
        /** While searching, leaves the search first (docs/editors/preferences/layout.md#search). */
        go:     (target: string) => void;
        /** Show a model's details, or none: in the area's sidebar, or in place of the page. */
        showModel?: (name: string | null) => void;
        /** The panel gone to last (`page/id`), highlighted briefly as it's shown. */
        flash?: { key: string | null };
    }

    const KEY = Symbol('preferences-panels');
    const PAGE = Symbol('preferences-page');

    const SECTION = Symbol('preferences-section');

    /** What a table in a panel asks of it while Preferences is searched: whether the panel
        matches, once it's been searched (PrefTable.svelte). */
    export interface SectionHit { readonly shows: boolean }

    export const useSectionHit = () => getContext<SectionHit | undefined>(SECTION);

    export const providePanels = (panels: Panels) => setContext(KEY, panels);
    export const usePanels = () => getContext<Panels | undefined>(KEY);

    /** The page the panels inside are on: every page is drawn while searching, not only the one shown. */
    export const providePage = (page: string) => setContext(PAGE, page);

</script>

<script lang="ts">

    import type { Snippet } from 'svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import Panel from '#lib/components/Panel.svelte';
    import { matches } from '#lib/utils/search.ts';
    import { tip } from '#lib/i18n/i18n.svelte.ts';
    import { pageInfo, tabOf } from './pages.ts';

    interface Props {
        /** The panel's own key on its page, kept while it's closed: the title is translated. */
        id:           string;
        title:        string;
        description?: string;
        actions?:     Snippet;
        children?:    Snippet;
    }

    let { id, title, description, actions, children }: Props = $props();

    const panels = usePanels();
    const page = getContext<string | undefined>(PAGE);
    const key = $derived(`${page ?? panels?.state.category}/${id}`);
    const query = $derived(panels?.search.query.trim() ?? '');

    // While searching, where it lives ("AI › Models"), a click away
    // (docs/editors/preferences/layout.md#search).
    const where = $derived.by(() => {
        if (!query || !page) return '';
        const info = pageInfo(page);
        const tab = tabOf(page, id);
        const named = tab ? info?.tabs.find((tb) => tb.id === tab)?.label : undefined;
        return named ? `${info?.label} › ${named}` : (info?.label ?? '');
    });

    // Without a Preferences around it, open and kept for as long as it's shown.
    let own_open = $state(true);
    const open = $derived(
        !panels ? own_open
        : query ? !panels.search.closed.includes(key)
        : !panels.state.closed.includes(key)
    );

    function toggle(next: boolean) {
        if (!panels) own_open = next;
        else {
            const at = query ? panels.search : panels.state;
            at.closed = next ? at.closed.filter((k) => k !== key) : [...at.closed, key];
        }
    }

    // Searched: what it says (its title, description, labels, hints and the values shown), and
    // again as that changes, since some pages fill in once the engine answers.
    let el = $state<HTMLDivElement>();
    let hit = $state(true);
    let checked = $state(false);
    $effect(() => {
        const search = panels?.search;
        if (!search || !query || !el) return;
        const at = key;
        const check = () => {
            hit = matches(query, el!.textContent);
            checked = true;
            search.found[at] = hit;
        };
        check();
        const watch = new MutationObserver(check);
        watch.observe(el, { subtree: true, childList: true, characterData: true });
        return () => {
            watch.disconnect();
            checked = false;
            delete search.found[at];
        };
    });
    setContext<SectionHit>(SECTION, { get shows() { return checked && hit; } });

</script>

<div class="ps" class:is-found={!!query} class:is-flash={!!panels?.flash && panels.flash.key === key} bind:this={el} hidden={!!query && !hit} data-pref={key}>
    {#if where}
        <button type="button" class="ps-where" data-tooltip={tip('Go to {place}', { place: where })} onclick={() => panels?.go(key)}>{where}</button>
    {/if}
    <Panel padding="0 var(--space-md)">
        <CollapsibleSection {title} {description} {open} {actions} divider={false} ontoggle={toggle}>
            <div class="ps-body">{@render children?.()}</div>
        </CollapsibleSection>
    </Panel>
</div>

<style>

    /* A card each, so what's together reads as together (E82a). */
    .ps { max-width: 52rem; scroll-margin-top: var(--space-md); }

    /* Many found at once: those out of view aren't laid out until scrolled to (E82b). */
    .ps.is-found { content-visibility: auto; contain-intrinsic-size: auto 8rem; }

    /* Where a found panel lives: quiet, over its card, as a breadcrumb is. */
    .ps-where {
        all:          unset;
        display:      block;
        width:        fit-content;
        margin-block-end:    var(--space-3xs);
        margin-inline-start: var(--space-2xs);
        color:        var(--colour-text-tertiary);
        font-size:    var(--font-size-2xs);
        cursor:       pointer;
    }
    .ps-where:hover         { color: var(--colour-text-primary); text-decoration: underline; }
    .ps-where:focus-visible { box-shadow: var(--shadow-focus-ring); border-radius: var(--radius-sm); }

    /* Gone to: the card's outline glows once, so the eye finds it (E82b). */
    .ps.is-flash :global(.pn-root) { animation: ps-flash 1.6s ease-out; }
    @keyframes ps-flash {
        0%, 40% { box-shadow: 0 0 0 2px var(--colour-accent); }
        100%    { box-shadow: 0 0 0 2px transparent; }
    }
    :global(:root[data-motion='reduce']) .ps.is-flash :global(.pn-root) { animation: none; box-shadow: 0 0 0 2px var(--colour-accent); }

    .ps-body {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        font-size:      var(--font-size-xs);
        color:          var(--colour-text-primary);
        line-height:    var(--font-leading-normal);
    }

</style>
