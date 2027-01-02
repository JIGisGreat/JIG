<!-- A button that opens a pop-up menu under it, like the View / Select / Add menus in a
     Blender editor header. Items run their `onclick` when picked; submenus fly out, and
     `searchable` filters every item. While it's open it follows its items as they change. Opened
     by a key (Down on the button too), its first item is pointed at; in a row of menus marked
     `data-menubar`, Left and Right go on to the next. -->
<script lang="ts" module>

    import type { PopupMenuItem } from './PopupMenu.svelte';

    export interface MenuButtonItem extends PopupMenuItem {
        onclick?:  () => void;
        children?: MenuButtonItem[];
        context?:  () => MenuButtonItem[];
    }

</script>

<script lang="ts">

    import type { Snippet } from 'svelte';
    import Button from './Button.svelte';
    import PopupMenu from './PopupMenu.svelte';
    import { line_start } from '#lib/utils/popup_style.ts';
    import { focusTabbed } from '#lib/utils/one_tab_stop.ts';

    interface Props {
        items:       MenuButtonItem[] | (() => MenuButtonItem[]);
        label?:      string;
        icon?:       string;
        aria_label?: string;
        tooltip?:    string;
        /** Menu title, shown above the items. */
        heading?:    string;
        searchable?: boolean;
        size?:       'xs' | 'sm';
        /** A compact-control row high (editor headers). */
        compact?:    boolean;
        disabled?:   boolean;
        /** `full` fills its container's width, as Button's. */
        width?:      'fit' | 'full';
        /** The menu drops from this instead of the button: as wide as it, or centred under it
            (a data-block selector's browser). */
        under?:      () => HTMLElement | undefined;
        /** Drawn in the button instead of `label` (the top bar's JIG, its word mark). */
        children?:   Snippet;
    }

    let {
        items,
        label,
        icon,
        aria_label,
        tooltip,
        heading,
        searchable = false,
        size       = 'sm',
        compact    = false,
        disabled   = false,
        width      = 'fit',
        under,
        children,
    }: Props = $props();

    let root_el: HTMLSpanElement | undefined = $state();
    let at = $state<{ x: number; y: number; above: number; under?: { left: number; width: number } } | null>(null);
    // Items are built as the menu opens and again as what they're built from changes, so a menu
    // opened before its list is read (a browser, as its editor comes) lists it once it is (H81).
    const shown = $derived(at ? (typeof items === 'function' ? items() : items) : []);

    let keyed = $state(false);

    function toggle(e?: MouseEvent) {
        keyed = !e || e.detail === 0;
        if (at) { at = null; return; }
        const r = root_el?.getBoundingClientRect();
        if (!r) return;
        const box = under?.()?.getBoundingClientRect();
        at = box
            ? { x: box.left, y: box.bottom + 2, above: box.top - 2, under: { left: box.left, width: box.width } }
            : { x: line_start(r), y: r.bottom + 2, above: r.top - 2 };
    }

    // Down opens it from a button reached by keyboard; one clicked leaves the arrows to the area.
    function keydown(e: KeyboardEvent) {
        if (at || disabled || e.key !== 'ArrowDown' || e.altKey || e.ctrlKey || e.metaKey || e.shiftKey || !focusTabbed()) return;
        e.preventDefault();
        e.stopPropagation();
        toggle();
    }

    /** The next menu of its row opened in its place, or the one before. */
    function sibling(way: 1 | -1) {
        const row = [...root_el?.closest('[data-menubar]')?.querySelectorAll<HTMLButtonElement>('button[aria-haspopup="menu"]:not(:disabled)') ?? []];
        const from = row.findIndex((b) => root_el?.contains(b));
        if (from < 0 || row.length < 2) return;
        const next = row[(from + way + row.length) % row.length];
        at = null;
        next.focus();
        next.click();
    }

</script>

<!-- While open, a press on the button is left to toggle, which closes the menu: the menu's own
     outside-press handler (`owner`) would close it first and let the click open it again. -->
<span class="mb" class:mb--full={width === 'full'} bind:this={root_el} role="presentation" onkeydown={keydown}>
    <Button variant={at ? 'solid' : 'ghost'} {size} {compact} {width} {icon} {aria_label} {tooltip} {disabled} aria_haspopup="menu" aria_expanded={!!at} onclick={toggle}>
        {#if children}{@render children()}{:else if label}{label}{/if}
    </Button>
</span>

{#if at}
    <PopupMenu
        compact
        x={at.x}
        y={at.y}
        above={at.above}
        under={at.under}
        items={shown}
        title={heading}
        {searchable}
        owner={root_el}
        {keyed}
        onsibling={sibling}
        onpick={(item) => (item as MenuButtonItem).onclick?.()}
        onclose={() => (at = null)}
    />
{/if}

<style>

    .mb       { display: inline-flex; }
    .mb--full { display: flex; width: 100%; }

</style>
