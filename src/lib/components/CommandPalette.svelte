<!-- A search over commands in one field, centred near the top of the window: the window's
     command palette (docs/editors/window/commands.md#command-palette), which its owner opens. While
     the field is empty, Recent and then the items in their order under their groups; searching
     lists them closest first, each with its subtitle (where it's from), as Blender's menu search
     does. Disabled items are shown but not run. At most `limit` are drawn, the closest, or while
     empty `limit` of each group, with a line saying how many more there are. Its owner can add what
     it finds elsewhere (`found`, asked for with `onquery`), listed after under its own headings and
     not ranked again, and read a word before the search with `narrow`, which says whether the
     items are searched and for what, and say what it left out (`notes`, `note`). The field is a
     combobox over the list (CommandPaletteList.svelte), the active option named as the arrows
     move, and a status says how many were found and what's left out. It's a modal dialog drawn
     as a manual popover (in the top layer, over everything) rather than `showModal()`, which made
     the rest of the page inert and so worked out the style of every element on it, about a third
     of opening it in a large window (E118): it keeps focus in itself, takes every click outside,
     and hides the rest of the page from assistive technology while it's open (./modal-trap.ts). -->
<script lang="ts">

    import { untrack } from 'svelte';
    import Icon from './Icon.svelte';
    import CommandPaletteList, { type Run } from './CommandPaletteList.svelte';
    import { ranked } from '#lib/utils/search.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { portal } from '#lib/utils/portal.ts';
    import { trapModal } from './modal-trap.ts';

    export interface CommandItem {
        id:        string;
        label:     string;
        /** Where it's from ("File › Open"), shown under it and searched. */
        subtitle?: string;
        /** Other words it's found by, not shown. */
        keywords?: string;
        icon?:     string;
        shortcut?: string;
        /** The heading it's listed under while the field is empty. */
        group?:    string;
        action:    () => void;
        disabled?: boolean;
        /** Its label and subtitle are the user's own, not translated. */
        mine?:     boolean;
    }

    interface Props {
        items:        CommandItem[];
        open?:        boolean;
        placeholder?: string;
        /** The dialog's name, for assistive technology. */
        label?:       string;
        /** Listed first while the field is empty, under Recent: some of `items`, picked last. */
        recent?:      CommandItem[];
        /** How many are drawn at most. */
        limit?:       number;
        /** Found by the owner for what's typed, after the items, under their groups. */
        found?:       CommandItem[];
        /** The owner is still looking. */
        pending?:     boolean;
        /** What's typed, for the owner to find more. */
        onquery?:     (query: string) => void;
        /** A line under each of `found`'s groups, by its heading: how many more there are. */
        notes?:       Record<string, string>;
        /** A line under everything: what couldn't be searched. */
        note?:        string;
        /** What the items are searched for, and whether they are at all. */
        narrow?:      (query: string) => { query: string; commands: boolean };
        /** A hint in the footer, after the keys'. */
        hint?:        string;
        onclose?:     () => void;
    }

    let {
        items,
        open        = $bindable(false),
        placeholder,
        label,
        recent      = [],
        limit       = 100,
        found: more = [],
        pending     = false,
        onquery,
        notes       = {},
        note        = '',
        narrow      = (q: string) => ({ query: q, commands: true }),
        hint,
        onclose,
    }: Props = $props();

    let query      = $state('');
    let active_idx = $state(0);
    let dialog_el: HTMLDivElement | undefined = $state();
    let input_el:  HTMLInputElement  | undefined = $state();
    const uid = $props.id();
    /** Ends the focus trap and hiding, and gives focus back, once it closes. */
    let release: (() => void) | null = null;

    const narrowed  = $derived(narrow(query));
    const searching = $derived(narrowed.query.trim() !== '');
    const found = $derived(!narrowed.commands ? []
        : searching ? ranked(items, narrowed.query, (it) => [it.label, it.subtitle, it.keywords])
        : query.trim() ? items
        : [...recent.map((it) => ({ ...it, group: t('Recent') })), ...items]);
    const own = $derived.by(() => {
        if (searching) return found.length > limit ? found.slice(0, limit) : found;
        const per = new Map<string | undefined, number>();
        return found.filter((it) => {
            const n = per.get(it.group) ?? 0;
            per.set(it.group, n + 1);
            return n < limit;
        });
    });
    const filtered = $derived(more.length ? [...own, ...more] : own);

    $effect(() => {
        const q = query;
        if (open) untrack(() => onquery?.(q));
    });

    /** Runs of items under one heading, in the order they're listed, so the arrow keys go down
        the list as it's drawn. Searching shows no headings. */
    const runs = $derived.by(() => {
        const out: Run[] = [];
        filtered.forEach((item, i) => {
            const g = searching && i < own.length ? undefined : item.group;
            const last = out[out.length - 1];
            if (last && last.group === g) last.items.push(item);
            else out.push({ group: g, start: i, items: [item] });
        });
        return out;
    });

    $effect(() => {
        if (open) {
            query      = '';
            active_idx = 0;
            queued     = null;
            // After the frame, so the panel is in the page before it's shown.
            requestAnimationFrame(() => {
                if (!open || !dialog_el || !input_el || release) return;
                dialog_el.showPopover();
                release = trapModal(dialog_el, input_el);
            });
        } else hide();
    });

    /** At once as it closes, before what it runs takes focus. */
    function hide() {
        if (!release) return;
        release();
        release = null;
        dialog_el?.hidePopover();
    }

    $effect(() => () => {
        release?.();
        release = null;
    });

    function close() {
        if (!open) return;
        open = false;
        hide();
        onclose?.();
    }

    /** Closed first, so what it opens (a dialog, a file dialog) isn't under the palette. */
    function run(item: CommandItem) {
        if (item.disabled) return;
        close();
        item.action();
    }

    function handle_keydown(e: KeyboardEvent) {
        const n = filtered.length;
        if (e.key === 'ArrowDown' && n) {
            e.preventDefault();
            active_idx = (active_idx + 1) % n;
        } else if (e.key === 'ArrowUp' && n) {
            e.preventDefault();
            active_idx = (active_idx - 1 + n) % n;
        } else if (e.key === 'Enter') {
            e.preventDefault();
            // Not one of the owner's while they're for what was typed before: while the owner is
            // still looking, Enter waits for its answer, then runs what's chosen then.
            if (pending && (active_idx >= own.length || !filtered[active_idx])) queued = query;
            else if (filtered[active_idx]) run(filtered[active_idx]);
        } else if (e.key === 'Escape') {
            // Its alone, not a modal's it was opened from (Preferences' wedge picker).
            e.preventDefault();
            e.stopPropagation();
            close();
        }
    }

    // Back to the first when what's typed changes; kept on its item as the owner's answer
    // arrives, so Enter runs what was chosen (B80).
    $effect(() => { void query; active_idx = 0; });
    let was: CommandItem[] = [];
    $effect(() => {
        const now = more;
        untrack(() => {
            const i = active_idx - own.length, at = i >= 0 ? now.findIndex((it) => it.id === was[i]?.id) : -1;
            if (i >= 0) active_idx = at >= 0 ? own.length + at : 0;
            was = now;
        });
    });

    /** What was typed when Enter was pressed before the owner answered (Q-29d): run once it has,
        unless more was typed meanwhile. */
    let queued: string | null = null;
    $effect(() => {
        if (pending || queued === null) return;
        const was_typed = queued;
        queued = null;
        untrack(() => {
            if (open && was_typed === query && filtered[active_idx]) run(filtered[active_idx]);
        });
    });

    const more_own = $derived(found.length > own.length ? t('{n} more: type to narrow the list', { n: found.length - own.length }) : '');
    /** Read by assistive technology as it changes, a line each: how many, and what's left out. */
    const status = $derived(filtered.length === 0
        ? [pending ? t('Searching…') : t('No results for "{query}"', { query })]
        : [t(['{n} result', '{n} results'], { n: filtered.length }), more_own, ...Object.values(notes), note].filter(Boolean));

</script>

<!-- A dialog only while open, so a search for open dialogs doesn't find it closed. -->
<!-- svelte-ignore a11y_no_noninteractive_element_interactions, a11y_no_static_element_interactions -->
<div
    class="cp-dialog"
    popover="manual"
    role={open ? 'dialog' : undefined}
    aria-modal={open ? 'true' : undefined}
    aria-label={open ? label : undefined}
    bind:this={dialog_el}
    use:portal
    onclick={(e) => { if (e.target === dialog_el) close(); }}
    onkeydown={handle_keydown}
>
    <div class="cp-panel">
        <div class="cp-search">
            <Icon icon="lucide:search" size="1rem" colour="var(--colour-text-secondary)" />
            <input
                class="cp-input"
                bind:this={input_el}
                bind:value={query}
                placeholder={placeholder ?? t('Search…')}
                type="search"
                role="combobox"
                aria-label={t('Search')}
                aria-expanded="true"
                aria-controls="{uid}-list"
                aria-autocomplete="list"
                aria-activedescendant={filtered.length ? `${uid}-${active_idx}` : undefined}
                autocomplete="off"
            />
            <kbd class="cp-esc">{t('Esc', null, 'key')}</kbd>
        </div>

        <CommandPaletteList
            id={uid}
            {runs}
            own={own.length}
            more={more_own}
            {notes}
            {note}
            {pending}
            {query}
            active={active_idx}
            onactive={(i) => (active_idx = i)}
            onpick={run}
        />
        <div class="sr-only" role="status">{#each status as line}<div>{line}</div>{/each}</div>

        <div class="cp-footer">
            <span class="cp-key"><kbd>↑</kbd><kbd>↓</kbd>{t('navigate')}</span>
            <span class="cp-key"><kbd>↵</kbd>{t('select')}</span>
            <span class="cp-key"><kbd>{t('Esc', null, 'key')}</kbd>{t('close')}</span>
            {#if hint}<span class="cp-hint" data-tooltip={hint}>{hint}</span>{/if}
        </div>
    </div>
</div>

<style>

    .cp-dialog {
        position:      fixed;
        inset:         0;
        margin:        auto;
        padding:       0;
        border:        none;
        background:    transparent;
        max-width:     100vw;
        max-height:    100dvh;
        width:         100vw;
        height:        100dvh;
        display:       flex;
        align-items:   flex-start;
        justify-content: center;
        padding-top:   10dvh;
        overflow:      visible;
        color:         inherit;
    }

    .cp-dialog::backdrop {
        background: color-mix(in srgb, var(--colour-bg-base) 60%, transparent);
        backdrop-filter: blur(4px);
    }

    .cp-dialog:not(:popover-open) { display: none; }

    .cp-panel {
        width:         40rem;
        max-width:     calc(100vw - 2rem);
        max-height:    70dvh;
        background:    var(--colour-bg-surface);
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-xl);
        box-shadow:    var(--shadow-md);
        /* Its own, as it's drawn in the top layer, outside the window that sets the UI's. */
        font-family:   var(--font-family-body);
        line-height:   var(--font-leading-normal);
        display:       flex;
        flex-direction: column;
        overflow:      hidden;
    }

    .cp-search { display: flex; align-items: center; gap: var(--space-sm); flex-shrink: 0; padding: var(--space-sm) var(--space-md); border-bottom: var(--border-width-sm) solid var(--colour-border-default); }

    .cp-input { flex: 1; border: none; background: transparent; color: var(--colour-text-primary); font: inherit; font-size: var(--font-size-md); outline: none; appearance: none; }

    .cp-input::placeholder { color: var(--colour-text-secondary); }
    .cp-input::-webkit-search-cancel-button { display: none; }

    .cp-esc {
        font-size:     var(--font-size-xs);
        color:         var(--colour-text-secondary);
        background:    var(--colour-bg-base);
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-sm);
        padding:       1px var(--space-2xs);
        font-family:   inherit;
        letter-spacing: normal;
        text-transform: none;
        flex-shrink:   0;
    }

    /* Base typography sizes bare spans; here they follow the footer. */
    .cp-footer {
        display:     flex;
        align-items: center;
        gap:         var(--space-md);
        padding:     var(--space-xs) var(--space-md);
        border-top:  var(--border-width-sm) solid var(--colour-border-default);
        background:  color-mix(in srgb, var(--colour-bg-base) 50%, var(--colour-bg-surface));
        font-size:   var(--font-size-xs);
        line-height: 1;
        color:       var(--colour-text-secondary);
        flex-shrink: 0;
    }

    .cp-footer span { font-size: inherit; line-height: inherit; color: inherit; }
    .cp-key { display: inline-flex; align-items: center; gap: var(--space-2xs); white-space: nowrap; }
    .cp-hint { margin-inline-start: auto; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

    .cp-footer kbd {
        display:         inline-flex;
        align-items:     center;
        justify-content: center;
        min-width:       1.8em;
        height:          1.8em;
        padding:         0 var(--space-2xs);
        background:      var(--colour-bg-surface);
        border:          var(--border-width-sm) solid var(--colour-border-default);
        border-radius:   var(--radius-sm);
        font:            inherit;
        letter-spacing:  normal;
        text-transform:  none;
        color:           var(--colour-text-primary);
    }

</style>
