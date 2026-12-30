<!-- The Contact editor (docs/editors/contact.md), editor type `contact`: one contact, with what the
     Contacts editor's sidebar can't show: the person at a glance, quick actions, their details
     in words, their notes as a document, the mail and events with them, and their history. It
     shows the active contact, as the Event editor shows the active event, unless it keeps its
     own (the pin); its sidebar is the contact's fields (`ContactForm`). Its sections are
     `ContactDetails`, `ContactNotes` and `ContactActivity`. -->
<script lang="ts">

    import { engineText } from '#lib/app/errors.ts';

    import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    import { untrack } from 'svelte';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import EditorSidebar from '#lib/app/EditorSidebar.svelte';
    import { editInSidebar } from '#lib/app/edit-in-sidebar.ts';
    import { areaMenu } from '#lib/app/area-menu.ts';
    import { regionLook } from '#lib/app/interface.svelte.ts';
    import { layout, type AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { typing } from '#lib/app/undo.svelte.ts';
    import { exact, relative } from '#lib/app/when.ts';
    import Button from '#lib/components/Button.svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import DataBlockSelector from '#lib/components/DataBlockSelector.svelte';
    import type { BrowserEntry, BrowserMenu } from '#lib/components/data-block-browser.ts';
    import { latest, savedAt } from '#lib/app/browser-entries.ts';
    import Icon from '#lib/components/Icon.svelte';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import Timeline, { type TimelineItem } from '#lib/components/Timeline.svelte';
    import { writeTo } from '#lib/editors/mail/mail-space.ts';
    import { peopleText } from '#lib/editors/mail/writing.svelte.ts';
    import ContactActivity from './ContactActivity.svelte';
    import ContactAvatar from './ContactAvatar.svelte';
    import ContactDetails from './ContactDetails.svelte';
    import ContactForm from './ContactForm.svelte';
    import ContactNotes from './ContactNotes.svelte';
    import { deleteContacts } from './contact-batches.ts';
    import { contactShown, contactSpace, setContactSection } from './contact-space.ts';
    import {
        books, bookColour, createContact, findBook, findContacts, getContact, loadBooks, onContactsChange, updateContact, writableBooks, newContact as makeContact,
        FIELDS, type Contact, type ContactFields
    } from './contacts.svelte.ts';
    import { exportTo } from './contacts-menus.ts';
    import { showInContacts } from './contacts-view.svelte.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = contactSpace(area);

    void loadBooks();

    // ── The contact shown ────────────────────────────────────────────────────

    const id = $derived(contactShown(area));
    let c = $state.raw<Contact | null>(null);
    let loaded = $state(false);
    let asked = 0;

    async function load(want: string | null) {
        const n = ++asked;
        const got = want ? await getContact(want) : null;
        if (n !== asked) return;
        c = got;
        loaded = true;
    }

    $effect(() => {
        const want = id;
        untrack(() => void load(want));
        return onContactsChange(() => void load(want));
    });

    /** Show another contact here: the pinned one changes, or the active one does. */
    function go(next: string | null) {
        if (space.pinned) space.contact = next;
        else layout.activeContact = next;
    }

    function pin() {
        space.pinned = !space.pinned;
        space.contact = space.pinned ? (c?.id ?? id) : null;
    }

    const book = $derived(c ? findBook(c.address_book) : undefined);
    const locked = $derived(!c || !!book?.read_only);
    /** What the page shows, clicked, is edited in the sidebar. */
    const edit = editInSidebar(() => area, () => (space.sidebar = true));
    const section = (name: string) => ({ open: !space.closed.includes(name), ontoggle: (open: boolean) => setContactSection(space, name, open) });

    // ── Changing it ──────────────────────────────────────────────────────────

    async function change(fields: ContactFields, name: string) {
        if (!c) return;
        const done = await updateContact(c.id, fields, name);
        if (done) await load(done.id);
    }

    let notes: ContactNotes | undefined = $state();

    async function remove() {
        if (!c || locked) return;
        await deleteContacts([c.id], c.name);
        await load(id);
    }

    /** Where a new contact goes: this one's address book when it can take one, else the first. */
    const home = $derived(book && !book.read_only ? book.id : writableBooks()[0]?.id);

    async function newContact() {
        const made = await makeContact(home);
        if (made) go(made.id);
    }

    async function duplicate() {
        if (!c) return;
        const fields = Object.fromEntries(FIELDS.map((k) => [k, c![k]])) as ContactFields;
        const made = await createContact({ ...fields, address_book: book?.read_only ? home : c.address_book }, t('Duplicate Contact'));
        if (made) go(made.id);
    }

    /** Write Email: a new message to their first address, or the one given. */
    const write = (address = c?.emails[0]?.value) => c && address && void writeTo(peopleText([{ name: c.name, address }]));

    // ── Header ───────────────────────────────────────────────────────────────

    /** The browser: the contacts of every address book, by name, the first few hundred. */
    let listed = $state.raw<Contact[]>([]);
    async function browse() {
        listed = (await findContacts('', '', books.list.map((b) => b.id), 300)) ?? [];
    }

    function browse_menu(): BrowserMenu {
        const all = listed.map((x): BrowserEntry => ({
            id: x.id,
            label: x.name || t('(No name)'),
            description: x.emails[0]?.value ?? x.organization,
            icon: 'lucide:user-round',
            checked: x.id === c?.id,
            kind: x.address_book,
            saved: savedAt(x.updated),
            onclick: () => go(x.id)
        }));
        const byId = new Map(all.map((e) => [e.id, e]));
        return {
            create: home ? [{ id: 'new', label: t('New Contact'), icon: 'lucide:user-plus', description: tip('In the address book of the one shown'), onclick: () => void newContact() }] : [],
            recent: latest(listed.filter((x) => x.updated), (x) => x.updated).map((x) => byId.get(x.id)!),
            all,
            kinds: books.list.map((b) => ({ id: b.id, label: b.name, name: b.name, icon: 'lucide:book-user' }))
        };
    }

    const contact_menu = (): MenuButtonItem[] => [
        { id: 'new', label: t('New Contact'), icon: 'lucide:user-plus', disabled: !home, onclick: () => void newContact() },
        { id: 'duplicate', label: t('Duplicate'), icon: 'lucide:copy', separator: true, disabled: !c || !home, onclick: () => void duplicate() },
        { id: 'write', label: t('Write Email'), icon: 'lucide:mail', disabled: !c?.emails.length, onclick: () => write() },
        { id: 'notes', label: t('Edit Notes'), icon: 'lucide:pencil', disabled: locked, onclick: () => void notes?.edit() },
        { id: 'export', label: t('Export…'), icon: 'lucide:upload', disabled: !c, onclick: () => c && exportTo(null, [c]) },
        { id: 'delete', label: t('Delete'), icon: 'lucide:trash-2', separator: true, disabled: locked, onclick: () => void remove() }
    ];

    const view_menu = (): MenuButtonItem[] => [
        { id: 'sidebar', label: t('Sidebar'), keys: t('N', null, 'key'), checked: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) },
        { id: 'pin', label: t('Keep This Contact Here'), icon: 'lucide:pin', checked: space.pinned, disabled: !c && !space.pinned, description: tip('Choosing a contact in a Contacts editor leaves this area as it is'), onclick: pin },
        ...(onWall() ? [] : [{ id: 'contacts', label: t('Show in Contacts'), icon: 'lucide:contact', separator: true, disabled: !c, onclick: () => c && void showInContacts(c.id) }]),
        { id: 'refresh', label: t('Refresh'), icon: 'lucide:refresh-cw', onclick: () => void load(id) },
        { id: 'area', label: t('Area'), separator: true, children: areaMenu(area.id) }
    ];

    function keydown(e: KeyboardEvent) {
        if (layout.hovered !== area.id || typing(e) || e.ctrlKey || e.metaKey || e.altKey || e.shiftKey) return;
        if (e.key.toLowerCase() !== 'n') return;
        space.sidebar = !space.sidebar;
        e.preventDefault();
    }

    // ── What it shows ────────────────────────────────────────────────────────

    const work = $derived(c ? [c.title, c.organization].filter(Boolean).join(' · ') : '');
    const website = (w: string) => (/^https?:\/\//i.test(w) ? w : `https://${w}`);

    const who = (by?: { kind?: string; text?: string }) => (by?.text === 'you' ? t('You') : (by?.text ?? 'JIG'));
    const history = $derived<TimelineItem[]>((c?.history ?? []).map((h) => ({
        title: engineText(h.text, h.said, t.engine),
        date: t('{who} · {when}', { who: who(h.by), when: relative(h.at) }),
        description: exact(h.at),
        icon: h.by?.kind === 'run' ? 'lucide:workflow' : 'lucide:user'
    })));

</script>

<svelte:window onkeydown={keydown} />

<AreaHeader {area} menus={() => [
    { id: 'contact', label: t('Contact'), items: contact_menu },
    { id: 'view', label: t('View'), items: view_menu }
]}>
    {#snippet centre()}
        <DataBlockSelector
            icon="lucide:square-user"
            noun={t('contact')}
            heading={t('Contacts')}
            browser={browse_menu}
            onbrowse={() => void browse()}
            name={c ? c.name || t('(No name)') : undefined}
            placeholder={t('No contact')}
            onrename={locked ? undefined : (name) => void change({ name }, t('Rename Contact'))}
            onnew={home ? () => void newContact() : undefined}
            pin={{ pinned: !!space.pinned, disabled: !c && !space.pinned, onclick: pin, label: t('Keep this contact here'), tooltip: space.pinned ? tip('Kept here: choosing a contact in a Contacts editor leaves this area') : tip('Keep this contact here, whatever contact is chosen elsewhere') }}
        />
    {/snippet}
    {#snippet right()}
        <HeaderToggles
            sidebar={{ shown: space.sidebar, onclick: () => (space.sidebar = !space.sidebar), tooltip: tip('Sidebar: its fields ({key})', { key: t('N', null, 'key') }) }}
        />
    {/snippet}
</AreaHeader>

<div class="ce" style={regionLook(area)}>
    <div class="ce-main nowheel" role="region" aria-label={t('Contact')}>
        {#if c}
            <div class="ce-page">
                <div class="ce-path" translate="no">
                    <Icon icon={book?.icon || 'lucide:book-user'} size="0.8rem" colour={bookColour(book)} />
                    {#if book?.account_name}<div>{book.account_name}</div><Icon icon="lucide:chevron-right" size="0.75rem" colour="currentColor" />{/if}
                    <div {@attach edit('address_book', locked || writableBooks().length < 2)}>{book?.name ?? t('An address book')}</div>
                    {#each c.groups as g (g)}<div class="ce-group" {@attach edit('groups', locked)}><Icon icon="lucide:tag" size="0.7rem" colour="currentColor" />{g}</div>{/each}
                </div>

                <div class="ce-who">
                    <ContactAvatar contact={c} size="var(--size-4xl)" />
                    <div class="ce-names">
                        <div class="ce-name" role="heading" aria-level="2" translate="no"><span {@attach edit('name', locked)}>{c.name || t('(No name)')}</span></div>
                        {#if work}<div class="ce-work" translate="no"><span {@attach edit('work', locked)}>{work}</span></div>{/if}
                        <div class="ce-facts">
                            {#if c.not_synced}<div class="ce-fact is-warning" data-tooltip={tip('Changed here and not yet sent to its server; it’s tried again until it goes')}><Icon icon="lucide:cloud-off" size="0.85rem" colour="currentColor" />{t('Not Synced')}</div>{/if}
                            {#if locked}<div class="ce-fact"><Icon icon="lucide:lock" size="0.85rem" colour="currentColor" />{t('Its server lets this address book only be read.')}</div>{/if}
                        </div>
                    </div>
                </div>

                {#if c.emails.length || c.phones.length || c.websites.length}
                    <div class="ce-actions">
                        {#if c.emails.length}<Button size="sm" variant="outline" icon="lucide:mail" tooltip={tip('A new message to {address} in a Mail editor', { address: c.emails[0].value })} onclick={() => write()}>{t('Write Email')}</Button>{/if}
                        {#if c.phones.length}<Button size="sm" variant="outline" icon="lucide:phone" href={`tel:${c.phones[0].value.replace(/[^\d+#*,;]/g, '')}`} tooltip={tip('Call {number}', { number: c.phones[0].value })}>{t('Call')}</Button>{/if}
                        {#if c.websites.length}<Button size="sm" variant="outline" icon="lucide:globe" onclick={() => c && window.open(website(c.websites[0]), '_blank', 'noopener,noreferrer')} tooltip={tip('Open {address} in the browser', { address: c.websites[0] })}>{t('Website')}</Button>{/if}
                    </div>
                {/if}

                <ContactDetails {c} {...section('details')} edit={(key) => edit(key, locked)} />

                <ContactNotes bind:this={notes} notes={c.notes} {locked} {...section('notes')} onsave={(text) => void change({ notes: text }, t('Change Notes'))} />

                <ContactActivity emails={c.emails.map((e) => e.value)} {...section('activity')} />

                <CollapsibleSection title={t('History')} description={tip('Who changed what, and when')} {...section('history')}>
                    <Timeline compact items={history} />
                </CollapsibleSection>
            </div>
        {:else if loaded}
            <div class="ce-empty">
                <Icon icon="lucide:square-user" size="2rem" colour="var(--colour-text-tertiary)" />
                <div>{id ? t('The contact shown here is gone.') : t('No contact chosen.')}</div>
                <div class="ce-hint">{t('Choose a contact in a Contacts editor and it shows here, or double-click one to open it. Their details, notes and history are here, their fields in the sidebar.')}</div>
            </div>
        {/if}
    </div>

    {#if space.sidebar}
        <EditorSidebar {area} tabs={[{ value: 'contact', label: t('Contact'), icon: 'lucide:square-user' }]} onclose={() => (space.sidebar = false)}>
            {#if c}
                {#key c.id}<ContactForm {c} full={false} onsave={(fields, name) => void change(fields, name)} />{/key}
            {:else}
                <div class="ce-none">{t('No contact chosen.')}</div>
            {/if}
        </EditorSidebar>
    {/if}
</div>

<style>

    .ce {
        display:    flex;
        flex:       1;
        min-height: 0;
    }

    .ce-main {
        flex:       1;
        min-width:  0;
        overflow-y: auto;
        padding:    var(--space-md);
    }

    .ce-page {
        display:         flex;
        flex-direction:  column;
        gap:             var(--space-md);
        width:           100%;
        max-width:       46rem;
        margin:          0 auto;
        padding:         var(--space-md);
        min-width:       0;
        border-radius:   var(--radius-md);
        background:      color-mix(in srgb, var(--colour-bg-surface) var(--region-opacity), transparent);
        backdrop-filter: blur(var(--region-blur));
        font-size:       var(--font-size-xs);
    }

    .ce-path {
        display:     flex;
        align-items: center;
        flex-wrap:   wrap;
        gap:         var(--space-2xs);
        color:       var(--colour-text-tertiary);
    }

    .ce-group {
        display:       flex;
        align-items:   center;
        gap:           var(--space-3xs);
        margin-inline-start:   var(--space-2xs);
        padding:       0 var(--space-2xs);
        border-radius: var(--radius-sm);
        background:    var(--colour-state-hover);
    }

    .ce-who {
        display:     flex;
        align-items: center;
        gap:         var(--space-md);
    }

    .ce-names {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
        min-width:      0;
    }

    .ce-name {
        font-size:     var(--font-size-lg);
        font-weight:   var(--font-weight-semibold);
        color:         var(--colour-text-primary);
        overflow-wrap: anywhere;
    }

    .ce-work { color: var(--colour-text-secondary); font-size: var(--font-size-sm); }

    .ce-facts {
        display:   flex;
        flex-wrap: wrap;
        gap:       var(--space-xs) var(--space-md);
        color:     var(--colour-text-secondary);
    }

    .ce-fact {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .ce-fact.is-warning { color: var(--colour-feedback-warning); }

    .ce-actions {
        display:   flex;
        flex-wrap: wrap;
        gap:       var(--space-xs);
    }

    .ce-hint { color: var(--colour-text-tertiary); }

    .ce-none {
        padding:   var(--space-sm);
        color:     var(--colour-text-tertiary);
        font-size: var(--font-size-xs);
    }

    .ce-empty {
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-xs);
        max-width:      28rem;
        margin:         var(--space-xl) auto;
        color:          var(--colour-text-secondary);
        font-size:      var(--font-size-sm);
        text-align:     center;
    }

    .ce-empty .ce-hint { font-size: var(--font-size-xs); }

</style>
