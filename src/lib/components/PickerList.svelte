<!-- A picker's options, in a panel: a search row over them (Enter picks the first match), then
     each group under its heading, the selected ones checked. Up and Down (Home and End outside
     the search) point at an option, going round, and Enter or Space picks it, from the search
     or from the element that keeps focus, whose owner hands them on (`keys`, a Select's trigger)
     and names the one pointed at (`onactive`; docs/editors/window/forms.md#keyboard). Select,
     Combobox and VariableInput show theirs in it. -->
<script lang="ts">

    import { tick, untrack } from 'svelte';
    import { ranked } from '#lib/utils/search.ts';
    import { stepIndex } from './menu-keys.ts';
    import Icon         from './Icon.svelte';
    import PickerSearch from './PickerSearch.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    export interface PickerItem {
        value:        string;
        label:        string;
        description?: string;
        icon?:        string;
        /** The icon's colour; the text's by default. */
        icon_colour?: string;
        disabled?:    boolean;
    }

    export interface PickerGroup {
        heading?:  string;
        items:     PickerItem[];
        /** Its heading folds it away; `collapsed` starts it so, unless it holds the one checked.
            A search shows every match, folded or not. */
        collapsible?: boolean;
        collapsed?:   boolean;
    }

    interface Props {
        groups:              PickerGroup[];
        /** The value, or values, checked. */
        selected?:           string | string[];
        multiple?:           boolean;
        search?:             boolean;
        search_placeholder?: string;
        /** The owner filters the groups as the search changes, rather than the list. */
        onsearch?:           (query: string) => void;
        empty_label?:        string;
        compact?:            boolean;
        aria_label?:         string;
        /** The value the keys point at: the selected one to start with, when opened by key. */
        active?:             string | null;
        /** The id of the option pointed at as it changes, for what keeps focus to name. */
        onactive?:           (id: string | undefined) => void;
        onpick:              (item: PickerItem) => void;
    }

    let {
        groups,
        selected,
        multiple           = false,
        search             = true,
        search_placeholder: given_search_placeholder,
        onsearch,
        empty_label: given_empty_label,
        compact            = false,
        aria_label,
        active             = $bindable(null),
        onactive,
        onpick,
    }: Props = $props();
    const empty_label = $derived(given_empty_label ?? t('No matches'));
    const search_placeholder = $derived(given_search_placeholder ?? t('Search…'));

    let query = $state('');
    // Each group's heading names it (`aria-labelledby`), by an id of this list's own.
    const uid = `pl-${Math.floor(Math.random() * 1e8)}`;
    // The collapsible groups opened or closed by hand, by place.
    let toggled = $state<Record<number, boolean>>({});

    const shown = $derived(
        onsearch || !query
            ? groups
            : groups.map(g => ({ ...g, items: ranked(g.items, query, i => [i.label, i.description]) }))
    );

    const folded = (g: PickerGroup, i: number) =>
        !!g.collapsible && !query && (toggled[i] ?? (!!g.collapsed && !g.items.some(it => is_selected(it.value))));

    const empty = $derived(shown.every(g => g.items.length === 0));

    const is_selected = (value: string) => Array.isArray(selected) ? selected.includes(value) : selected === value;

    function pick(item: PickerItem) {
        if (!item.disabled) onpick(item);
    }

    // The options shown, in order, each with its id, for the keys.
    const flat = $derived(shown.flatMap((g, i) => (folded(g, i) ? [] : g.items.map((item, j) => ({ item, id: `${uid}-${i}-${j}` })))));
    const active_id = $derived(active === null ? undefined : flat.find((o) => o.item.value === active)?.id);

    // While a search narrows the list, its first match is pointed at, which Enter picks, as the
    // Add menu's search has it; nothing once the search is cleared.
    let searched = false;
    $effect(() => {
        if (!query && !searched) return;
        searched = !!query;
        const first = query ? flat.find((o) => !o.item.disabled)?.item.value ?? null : null;
        untrack(() => (active = first));
    });

    /** A key that points at an option or picks the one pointed at; `typing` in the search, where
        Home, End and Space are the field's. From none pointed at, it starts at the selected one. */
    function move(e: KeyboardEvent, typing: boolean): boolean {
        if (e.altKey || e.ctrlKey || e.metaKey || (typing && (e.key === 'Home' || e.key === 'End'))) return false;
        const enabled = flat.filter((o) => !o.item.disabled);
        const from = active ?? (typeof selected === 'string' ? selected : null);
        const at = enabled.findIndex((o) => o.item.value === from);
        const to = stepIndex(e.key, enabled.length, at);
        if (to !== null) {
            active = enabled[to].item.value;
            void tick().then(() => active_id && document.getElementById(active_id)?.scrollIntoView({ block: 'nearest' }));
        } else if ((e.key === 'Enter' || (!typing && e.key === ' ')) && active !== null && at >= 0) pick(enabled[at].item);
        else return false;
        e.preventDefault();
        return true;
    }

    /** A key pressed where focus stays while it's open (a Select's trigger): whether it used it. */
    export function keys(e: KeyboardEvent): boolean {
        return move(e, false);
    }

    // Told from an effect, which a list fading out no longer runs.
    $effect(() => onactive?.(active_id));

    // The pointer takes over from the keys once it moves, not as the list scrolls under it (QA-58).
    let pointer_at = '';
    function pointer(e: PointerEvent) {
        const at = `${e.clientX},${e.clientY}`;
        if (pointer_at && at !== pointer_at && active !== null) active = null;
        pointer_at = at;
    }

    function search_keydown(e: KeyboardEvent) {
        if (move(e, true) || e.key !== 'Enter') return;
        e.preventDefault();
        // With nothing typed, the first shown: never one in a folded group (a search unfolds them).
        const first = shown.flatMap((g, i) => (folded(g, i) ? [] : g.items)).find(i => !i.disabled);
        if (first) pick(first);
    }

</script>

{#if search}
    <PickerSearch bind:value={query} placeholder={search_placeholder} aria_label={aria_label ? t('Search {name}', { name: aria_label }) : t('Search options')}
        {compact} activedescendant={active_id} onkeydown={search_keydown} oninput={onsearch} />
{/if}
<!-- The pointer moving over it takes over from the keys; focus stays on the trigger or search. -->
<!-- svelte-ignore a11y_interactive_supports_focus -->
<div class="pl" class:is-compact={compact} role="listbox" aria-label={aria_label} aria-multiselectable={multiple || undefined} onpointermove={pointer}>
    {#each shown as group, g (g)}
        {@const closed = folded(group, g)}
        {@const named = !!group.heading && group.items.length > 0}
        <!-- Each group a group of the listbox, named by its heading, so the listbox holds only
             options and groups of them. -->
        <div class="pl-group" role="group" aria-labelledby={named ? `${uid}-${g}` : undefined}>
            {#if named && group.collapsible}
                <button type="button" id="{uid}-{g}" class="pl-heading pl-fold" aria-expanded={!closed} onclick={() => (toggled[g] = !closed)}>
                    <Icon icon={closed ? 'lucide:chevron-right' : 'lucide:chevron-down'} size="0.75rem" colour="currentColor" />
                    {group.heading}
                </button>
            {:else if named}
                <div id="{uid}-{g}" class="pl-heading">{group.heading}</div>
            {/if}
            {#each closed ? [] : group.items as item, j (item.value)}
                {@const on = is_selected(item.value)}
                <button
                    type="button"
                    id="{uid}-{g}-{j}"
                    class="pl-option"
                    class:is-selected={on}
                    class:is-active={active === item.value}
                    disabled={item.disabled}
                    role="option"
                    aria-selected={on}
                    onclick={() => pick(item)}
                >
                    {#if item.icon}
                        <span class="pl-icon"><Icon icon={item.icon} size={compact ? '0.75rem' : '1rem'} colour={item.icon_colour ?? 'currentColor'} /></span>
                    {/if}
                    <span class="pl-text">
                        <span class="pl-label">{item.label}</span>
                        {#if item.description}
                            <span class="pl-desc">{item.description}</span>
                        {/if}
                    </span>
                    {#if on}
                        <span class="pl-check"><Icon icon="lucide:check" size={compact ? '0.75rem' : '0.875rem'} colour="currentColor" /></span>
                    {/if}
                </button>
            {/each}
        </div>
    {/each}
    {#if empty}
        <div class="pl-empty">{empty_label}</div>
    {/if}
</div>

<style>

    .pl {
        display:         flex;
        flex-direction:  column;
        max-height:      18rem;
        padding:         var(--space-2xs);
        overflow-y:      auto;
        scrollbar-width: thin;
    }

    .pl-group {
        display:        flex;
        flex-direction: column;
        flex-shrink:    0;
    }

    .pl-heading {
        padding:        var(--space-xs) var(--space-sm) var(--space-3xs);
        font-size:      var(--font-size-2xs);
        font-weight:    var(--font-weight-semibold);
        color:          var(--colour-text-tertiary);
        text-transform: uppercase;
        letter-spacing: 0.06em;
    }

    .pl-fold {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
        flex-shrink: 0;
        border:      none;
        background:  none;
        cursor:      pointer;
        text-align:  start;
    }

    .pl-fold:hover         { color: var(--colour-text-secondary); }
    .pl-fold:focus-visible { box-shadow: var(--shadow-focus-ring); outline: none; }

    .pl-option {
        display:         flex;
        align-items:     center;
        justify-content: space-between;
        gap:             var(--space-sm);
        /* The list is a flex column: an option would shrink to fit it, its description spilling
           over the next one. */
        flex-shrink:     0;
        width:           100%;
        min-height:      3rem;
        padding:         var(--space-sm);
        border:          none;
        border-radius:   calc(var(--radius-lg) * var(--menu-item-roundness));
        background:      var(--colour-menu-item-inner);
        color:           var(--colour-menu-item-text);
        cursor:          pointer;
        text-align:      start;
        transition:      background var(--duration-fast) var(--ease-out);
    }

    /* Pointed at, as a menu's item is; the one chosen has its check mark. */
    .pl-option:hover:not(:disabled),
    .pl-option.is-active,
    .pl-option:focus-visible        { background: var(--colour-menu-item-inner-selected); color: var(--colour-menu-item-text-selected); }
    .pl-option:disabled             { opacity: 0.4; cursor: not-allowed; }

    .pl-icon,
    .pl-check {
        display:     flex;
        flex-shrink: 0;
        align-items: center;
        color:       var(--colour-text-secondary);
    }

    .pl-check { color: var(--colour-menu-item-item); }

    .pl-text {
        display:        flex;
        flex-direction: column;
        flex:           1;
        gap:            var(--space-3xs);
        min-width:      0;
    }

    .pl-label {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-normal);
        color:       inherit;
        line-height: var(--font-leading-tight);
    }

    .pl-desc {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-normal);
        color:       var(--colour-text-secondary);
        line-height: var(--font-leading-normal);
        opacity:     0.8;
    }

    .pl-empty {
        padding:   var(--space-sm);
        font-size: var(--font-size-sm);
        color:     var(--colour-text-tertiary);
    }

    /* ---- Compact ---- */

    .pl.is-compact {
        max-height: 16rem;
        padding:    var(--space-3xs);
    }

    .is-compact .pl-option {
        min-height:    0;
        padding:       var(--space-2xs) var(--space-xs);
        border-radius: calc(var(--control-compact-radius) * var(--menu-item-roundness));
    }

    .is-compact .pl-label {
        font-size:   var(--control-compact-font-size);
        white-space: nowrap;
    }

    .is-compact .pl-desc { font-size: var(--font-size-2xs); }

    .is-compact .pl-heading,
    .is-compact .pl-empty {
        padding:   var(--space-2xs) var(--space-xs);
        font-size: var(--control-compact-font-size);
    }

</style>
