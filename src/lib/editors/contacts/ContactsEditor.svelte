<!-- The Contacts editor (docs/editors/contacts.md): the user's address books and contacts, as
     Google Contacts shows them. The address books and groups on the left (T), the contacts in the
     middle, and the selected contact's fields in the sidebar (N). Its state is a ContactsView
     (`contacts-view.svelte.ts`), and its menus and keys are in `contacts-menus.ts`. -->
<script lang="ts">

    import { onDestroy, untrack } from 'svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import EditorSidebar from '#lib/app/EditorSidebar.svelte';
    import EditorToolbar from '#lib/app/EditorToolbar.svelte';
    import IconDialog from '#lib/app/IconDialog.svelte';
    import { filtersInHeader, setView } from '#lib/app/interface.svelte.ts';
    import { layout, type AreaLeaf } from '#lib/app/layout.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import FilterButton from '#lib/components/FilterButton.svelte';
    import SearchInput from '#lib/components/SearchInput.svelte';
    import SegmentedControl from '#lib/components/SegmentedControl.svelte';
    import Select from '#lib/components/Select.svelte';
    import AddressBooksPanel from './AddressBooksPanel.svelte';
    import ContactRows from './ContactRows.svelte';
    import ContactSidebar from './ContactSidebar.svelte';
    import { findBook, loadBooks, syncBook, updateBook } from './contacts.svelte.ts';
    import { contactMenu, keydown, viewMenu } from './contacts-menus.ts';
    import { ContactsView } from './contacts-view.svelte.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const cv = new ContactsView(area);
    const { space } = cv;

    // Opened, its accounts' address books shown are synced, quietly: what goes wrong is on the
    // address book's row (docs/communication/contacts.md#address-books). One gone before they're
    // read asks no more of its view, whose deriveds went with it.
    let gone = false;
    onDestroy(() => (gone = true));
    void loadBooks().then(() => {
        if (gone) return;
        for (const b of cv.scoped) if (b.kind === 'account') void syncBook(b.id, true);
    });

    // The contacts shown, asked again when the address books, group or search change (search a
    // moment after typing settles), and as they change.
    const ids_key = $derived(cv.ids.join(','));
    $effect(() => {
        void [ids_key, space.group, space.query];
        const tk = setTimeout(() => untrack(() => void cv.load(true)), space.query.trim() ? 200 : 0);
        return () => clearTimeout(tk);
    });
    $effect(() => cv.follow());
    $effect(() => {
        void space.selected;
        untrack(() => void cv.loadDetail());
    });
    // The contact chosen is the window's active one, which Contact editors show.
    $effect(() => {
        const id = space.selected;
        if (id) untrack(() => { layout.activeContact = id; });
    });

    let search_box: HTMLDivElement | undefined = $state();
    const focusSearch = () => search_box?.querySelector('input')?.focus();
    const icon_book = $derived(cv.icon_for ? findBook(cv.icon_for) : undefined);

    const book_options = $derived([{ value: '', label: t('All Contacts') }, ...cv.scoped.map((b) => ({ value: b.id, label: b.name }))]);
    const group_options = $derived([{ value: '', label: t('Any Group') }, ...cv.groups.map((g) => ({ value: g.name, label: g.name }))]);
    const displays = $derived([{ value: 'list', label: t('List'), icon: 'lucide:list' }, { value: 'cards', label: t('Cards'), icon: 'lucide:layout-grid' }]);
    const filter_label = $derived([cv.book?.name, space.group].filter(Boolean).join(' · '));

</script>

<svelte:window onkeydown={(e) => keydown(cv, e, focusSearch)} />

<AreaHeader {area} menus={() => [
    { id: 'contact', label: t('Contact'), items: () => contactMenu(cv) },
    { id: 'view', label: t('View'), items: () => viewMenu(cv) }
]}>
    {#snippet left()}
        <Button size="xs" compact variant="ghost" icon="lucide:user-plus" tooltip={tip('New contact ({key})', { key: t('C', null, 'key') })} onclick={() => void cv.make()}>{t('New')}</Button>
    {/snippet}
    {#snippet centre()}
        <div class="co-tools">
            <div class="co-search" bind:this={search_box}>
                <SearchInput compact aria_label={t('Search contacts')} bind:value={space.query} />
            </div>
            <FilterButton inline={filtersInHeader(area)} active={!!filter_label} label={filter_label} onreset={() => cv.show('')}>
                <Select compact label={t('Address Book')} options={book_options} value={space.book} onchange={(o) => o && cv.show(o.value)} />
                <Select compact label={t('Group')} options={group_options} value={space.group} disabled={!cv.groups.length && !space.group} onchange={(o) => o && cv.show(space.book, o.value)} />
            </FilterButton>
        </div>
    {/snippet}
    {#snippet right()}
        <SegmentedControl compact icon_only aria_label={t('Display')} options={displays} value={cv.display} onchange={(v) => setView(area, 'display', v)} />
        <HeaderToggles
            toolbar={{ shown: space.books, onclick: () => (space.books = !space.books), label: t('Address Books'), tooltip: tip('Address books ({key})', { key: t('T', null, 'key') }) }}
            sidebar={{ shown: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) }}
        />
    {/snippet}
</AreaHeader>

<div class="co">
    {#if space.books}
        <EditorToolbar {area} width="14rem" label={t('Address Books')}>
            <AddressBooksPanel {cv} />
        </EditorToolbar>
    {/if}
    <div class="co-main" role="region" aria-label={t('Contacts')}>
        <ContactRows {cv} />
    </div>
    {#if space.sidebar}
        <EditorSidebar {area} tabs={[{ value: 'contact', label: t('Contact'), icon: 'lucide:square-user' }]} onclose={() => (space.sidebar = false)}>
            <ContactSidebar {cv} />
        </EditorSidebar>
    {/if}
</div>

{#if icon_book}
    <IconDialog
        title={t('Address Book Icon')}
        icon={icon_book.icon ?? ''}
        colour=""
        none={t('No Icon')}
        onchange={(icon) => void updateBook(icon_book.id, { icon: icon || null }, t('Change Address Book Icon'))}
        onclose={() => (cv.icon_for = null)}
    />
{/if}

<style>

    .co {
        display:    flex;
        flex:       1;
        min-height: 0;
    }

    .co-main {
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-width:      0;
    }

    .co-tools {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        min-width:   0;
    }

    .co-search { min-width: 10rem; }

</style>
