<!-- What an editor shows, and what acts on it: Blender's data-block selector (`template_ID`).
     The browser, the name in its field with the unsaved dot inside it, then Save, the editor's
     own (`extra`), New, Open and Close, in Blender's order, then the pin that keeps the area on
     what it shows, as Blender's Image Editor has beside its selector. The browser is a mega menu
     (DataBlockBrowser) centred under the whole selector. With nothing shown, New and Open have
     their labels, as Blender's New does. Right-clicking an item the browser lists offers Rename,
     which shows it and selects its name here, then the item's own `context` (what its editor's
     list offers). One per header, in its middle (docs/editors/window/area-header.md). -->
<script lang="ts" module>

    /** A Rename picked in a browser, waiting for what it picked to be shown. */
    let renaming: { heading: string; before: string | undefined } | null = null;

    /** Select the name to type over in the selector headed `heading` once it shows another than
        `before`: what New made, renamed at once, as Blender does a new one. */
    export function renameWhenShown(heading: string, before: string | undefined): void {
        const asked = { heading, before };
        renaming = asked;
        setTimeout(() => { if (renaming === asked) renaming = null; }, 3000);
    }

</script>

<script lang="ts">

    import { tick, type Snippet } from 'svelte';
    import Button from './Button.svelte';
    import DataBlockBrowser from './DataBlockBrowser.svelte';
    import type { BrowserEntry, BrowserMenu } from './data-block-browser.ts';
    import Icon from './Icon.svelte';
    import type { MenuButtonItem } from './MenuButton.svelte';
    import TextField from './TextField.svelte';
    import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        /** The browser's icon (or, without `browser`, a plain icon). */
        icon:          string;
        /** What it shows, singular and plural, in the language shown: "workflow", "Workflows". */
        noun:          string;
        heading:       string;
        /** The browser (docs/editors/window/area-header.md#the-data-block-selector). Left out,
            there's nothing to switch to (Home's dashboard). Entries that are something to show give
            `context` (even an empty list) for their right-click, which starts with Rename; their
            `onclick` shows them. */
        browser?:      () => BrowserMenu;
        /** Before the browser opens: read the list again. */
        onbrowse?:     () => void;
        /** What's shown: none, and only the browser, New and Open are there. */
        name?:         string;
        /** Renames it, with the name typed (trimmed, not empty, changed). Left out, the name is read-only. */
        onrename?:     (name: string) => void;
        /** The name's tooltip (a text's path). */
        tooltip?:      string;
        placeholder?:  string;
        dirty?:        boolean;
        /** Nothing can change it (a locked workflow): the name can't be edited either. */
        locked?:       boolean;
        onsave?:       () => void;
        save_disabled?: boolean;
        onnew?:        () => void;
        new_title?:    string;
        onopen?:       () => void;
        open_title?:   string;
        onclose?:      () => void;
        close_title?:  string;
        /** The editor's own, after Save (an Unlock, Keep Chat, a terminal's folder). */
        extra?:        Snippet;
        /** Pinned, the area keeps what it shows whatever is chosen elsewhere (Keep This Task
            Here): its name and what it says, pinned or not. */
        pin?:          { pinned: boolean; onclick: () => void; label: string; tooltip: string; disabled?: boolean };
    }

    let {
        icon,
        noun,
        heading,
        browser,
        onbrowse,
        name,
        onrename,
        tooltip,
        placeholder,
        dirty          = false,
        locked         = false,
        onsave,
        save_disabled  = false,
        onnew,
        new_title,
        onopen,
        open_title,
        onclose,
        close_title,
        extra,
        pin,
    }: Props = $props();

    /** "Workflow name": the noun, given in the language shown, starts the sentence. */
    const name_label = $derived.by(() => {
        const text = t('{noun} name', { noun });
        return text.charAt(0).toLocaleUpperCase(locale()) + text.slice(1);
    });

    let root_el: HTMLDivElement | undefined = $state();
    const shown = $derived(name !== undefined);
    const field = (e: Event) => e.currentTarget as HTMLInputElement;

    // Rename from the browser: once the item picked is shown, its name is selected to type over,
    // by whichever selector of its kind then shows it (an editor may draw a new one for it).
    $effect(() => {
        if (name === undefined || !renaming || renaming.heading !== heading || renaming.before === name) return;
        renaming = null;
        void select_name();
    });

    async function select_name() {
        await tick();
        const el = root_el?.querySelector<HTMLInputElement>('.dbs-name input');
        el?.focus();
        el?.select();
    }

    function rename(item: MenuButtonItem) {
        if (item.checked) { void select_name(); return; }
        const asked = { heading, before: name };
        renaming = asked;
        item.onclick?.();
        setTimeout(() => { if (renaming === asked) renaming = null; }, 3000);
    }

    /** An item with Rename first in its right-click, and those in it. */
    function add<T extends MenuButtonItem>(item: T): T {
        if (!onrename) return item;
        if (item.children?.length) return { ...item, children: item.children.map(add) };
        const own = item.context;
        if (!own) return item;
        return {
            ...item,
            context: () => [
                { id: 'rename', label: t('Rename'), icon: 'lucide:pencil', onclick: () => rename(item) },
                ...own().filter((i) => i.id !== 'rename').map((i, n) => (n === 0 ? { ...i, separator: true } : i))
            ]
        };
    }

    /** The browser's entries, each with Rename first in its right-click. */
    function browse_menu(): BrowserMenu {
        const m = browser!();
        const each = (list: BrowserEntry[]) => list.map((e) => add(e));
        return {
            ...m,
            recent: each(m.recent),
            all: each(m.all),
            lists: m.lists?.map((l) => ({ ...l, entries: each(l.entries) })),
            assets: m.assets && each(m.assets)
        };
    }

    function change(e: Event) {
        const el = field(e);
        const next = el.value.trim();
        if (!onrename || !next || next === name) el.value = name ?? '';
        else onrename(next);
    }

    function keydown(e: KeyboardEvent) {
        // Typing here isn't the editor's shortcuts.
        e.stopPropagation();
        if (e.key === 'Enter') field(e).blur();
        else if (e.key === 'Escape') {
            field(e).value = name ?? '';
            field(e).blur();
        }
    }

</script>

<div class="dbs" bind:this={root_el} role="group" aria-label={heading}>
    {#if browser}
        <div class="dbs-browse" onclickcapture={onbrowse} role="presentation">
            <DataBlockBrowser {icon} {heading} aria_label={t('Browse {heading}', { heading })} tooltip={tip('Browse {heading}', { heading })} menu={browse_menu} under={() => root_el} />
        </div>
    {:else}
        <div class="dbs-icon"><Icon {icon} size="0.85rem" colour="var(--colour-text-secondary)" /></div>
    {/if}

    {#if shown}
        <div class="dbs-name" data-tooltip={tooltip}>
            <TextField
                compact
                aria_label={name_label}
                value={name}
                {placeholder}
                disabled={locked}
                readonly={!onrename}
                onchange={change}
                onkeydown={keydown}
            >
                {#snippet suffix()}
                    <!-- Its place is kept while there's nothing to mark, so the name doesn't move. -->
                    <div class="dbs-dirty">
                        {#if dirty}<div data-tooltip={tip('Unsaved changes')} role="img" aria-label={t('Unsaved changes')}>●</div>{/if}
                    </div>
                {/snippet}
            </TextField>
        </div>
        {#if onsave}
            <Button size="xs" compact variant="ghost" icon="lucide:save" aria_label={t('Save')} tooltip={tip('Save (Ctrl+S)')} disabled={save_disabled} onclick={onsave} />
        {/if}
    {/if}

    {@render extra?.()}

    {#if onnew}
        {#if shown}
            <Button size="xs" compact variant="ghost" icon="lucide:plus" aria_label={t('New')} tooltip={new_title ?? tip('New {noun}', { noun })} onclick={onnew} />
        {:else}
            <Button size="xs" compact variant="ghost" icon="lucide:plus" tooltip={new_title ?? tip('New {noun}', { noun })} onclick={onnew}>{t('New')}</Button>
        {/if}
    {/if}
    {#if onopen}
        {#if shown}
            <Button size="xs" compact variant="ghost" icon="lucide:folder-open" aria_label={t('Open')} tooltip={open_title ?? tip('Open a {noun}', { noun })} onclick={onopen} />
        {:else}
            <Button size="xs" compact variant="ghost" icon="lucide:folder-open" tooltip={open_title ?? tip('Open a {noun}', { noun })} onclick={onopen}>{t('Open')}</Button>
        {/if}
    {/if}
    {#if shown && onclose}
        <Button size="xs" compact variant="ghost" icon="lucide:x" aria_label={t('Close {noun}', { noun })} tooltip={close_title ?? tip('Close the {noun}', { noun })} onclick={onclose} />
    {/if}
    {#if pin}
        <Button size="xs" compact variant={pin.pinned ? 'solid' : 'ghost'} icon="lucide:pin" aria_label={pin.label} tooltip={pin.tooltip} disabled={pin.disabled} onclick={pin.onclick} />
    {/if}
</div>

<style>

    .dbs {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
        min-width:   0;
    }

    .dbs-browse, .dbs-icon { display: inline-flex; flex-shrink: 0; }

    .dbs-icon { padding-inline: var(--space-3xs); }

    /* One width everywhere, sized to the header it's in (`cqi`), with the dot inside the field;
       `--dbs-name-width` for a narrower one (the top bar's project). */
    .dbs-name { width: var(--dbs-name-width, clamp(8rem, 30cqi, 16rem)); flex-shrink: 1; min-width: 6rem; }

    .dbs-dirty { width: 1ch; color: var(--colour-feedback-warning); font-size: var(--font-size-xs); }

</style>
