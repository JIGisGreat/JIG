<!-- A data-block selector's browser as a mega menu
     (docs/editors/window/area-header.md#the-data-block-selector): its button, and under it Create,
     Recent, the editor's own lists, All, the kinds and Assets as tabs, or one list when it holds a
     few (`browserItems`). It opens on Recent (All when there's none) with the search focused, so
     typing a name and Enter shows it; the details panel says what's known of the item pointed at,
     and shows its picture when it has one (an image). Its items are built while it's open, so it
     follows what they're built from, as MenuButton's do. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import Button from './Button.svelte';
    import MegaMenu from './MegaMenu.svelte';
    import MenuDetails from './MenuDetails.svelte';
    import { search, type PopupMenuItem } from './popup-menu.ts';
    import { browserFound, browserItems, catalogueHeading, type BrowserEntry, type BrowserItem, type BrowserMenu } from './data-block-browser.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        icon:        string;
        /** Its title, in the language shown: "Workflows". */
        heading:     string;
        aria_label:  string;
        tooltip?:    string;
        menu:        () => BrowserMenu;
        /** The menu drops from this, centred under it (the whole selector). */
        under:       () => HTMLElement | undefined;
    }

    let { icon, heading, aria_label, tooltip, menu, under }: Props = $props();

    let root_el: HTMLSpanElement | undefined = $state();
    let at = $state<{ y: number; under: { left: number; width: number } } | null>(null);

    const shown = $derived(at ? menu() : null);
    // What's typed, for a menu that searches beyond the entries it holds (`search`).
    let query = $state('');
    $effect(() => {
        const q = query;
        untrack(() => shown?.search?.(q));
    });
    const labels = $derived({ create: t('Create'), recent: t('Recent', null, 'items'), all: t('All'), assets: t('Assets'), unassigned: t('Unassigned') });
    const items = $derived(shown ? browserItems(shown, labels, heading) : []);
    /** What each item is, by id, for the details. */
    const entries = $derived(new Map<string, BrowserEntry>(shown ? [...shown.recent, ...shown.all, ...(shown.assets ?? [])].map((e) => [e.id, e]) : []));
    const kinds = $derived(new Map((shown?.kinds ?? []).map((k) => [k.id, k.name])));

    function toggle() {
        if (at) { at = null; return; }
        const box = (under() ?? root_el)?.getBoundingClientRect();
        if (box) at = { y: box.bottom + 2, under: { left: box.left, width: box.width } };
    }

    function facts(item: PopupMenuItem | null): { label: string; value: string }[] {
        const e = item ? entries.get(item.id) : undefined;
        if (!e) return [];
        const kind = e.kind ? kinds.get(e.kind) : undefined;
        const saved = e.saved?.();
        return [
            ...(kind ? [{ label: t('Kind'), value: kind }] : []),
            ...(e.catalogue !== undefined ? [{ label: t('Catalogue'), value: e.catalogue ? catalogueHeading(e.catalogue) : t('Unassigned') }] : []),
            ...(saved ? [{ label: t('Last saved'), value: saved }] : [])
        ];
    }

</script>

<!-- While open, a press on the button is left to toggle, which closes the menu, as MenuButton's. -->
<span class="dbb" bind:this={root_el}>
    <Button variant={at ? 'solid' : 'ghost'} size="xs" compact {icon} {aria_label} {tooltip} aria_haspopup="menu" aria_expanded={!!at} onclick={toggle} />
</span>

{#if at}
    <MegaMenu
        x={at.under.left}
        y={at.y}
        under={at.under}
        fit
        {items}
        title={heading}
        tab={['recent', 'all']}
        owner={root_el}
        bind:query
        find={(leaves, q) => browserFound(leaves, q, shown?.found, search)}
        onpick={(item) => (item as BrowserItem).onclick?.()}
        onclose={() => { at = null; query = ''; }}
    >
        {#snippet details(item: PopupMenuItem | null)}
            <MenuDetails {item} path="" facts={facts(item)} picture={item ? entries.get(item.id)?.picture?.() : undefined} none={t('Point at something to see what it is.')} />
        {/snippet}
    </MegaMenu>
{/if}

<style>

    .dbb { display: inline-flex; }

</style>
