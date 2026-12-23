<!-- A contact's fields (docs/editors/contacts.md#layout), the Contacts editor's sidebar and, with
     `full` off, the Contact editor's, which leaves out the notes and history its body shows. Each
     is saved as it's changed, an undo step: its photo, the name's parts, email
     addresses, phone numbers and addresses with their labels, organization, job title, birthday
     and anniversary, websites, groups, notes, and the address book it's in; then its history. A
     contact of an address book its server lets only be read is shown, not changed; one changed
     here and not yet sent says Not Synced. -->
<script lang="ts">

    import { engineText } from '#lib/app/errors.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { iso_day, parse_day } from '#lib/utils/calendar.ts';
    import Button from '#lib/components/Button.svelte';
    import DatePicker from '#lib/components/DatePicker.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import Select from '#lib/components/Select.svelte';
    import TagInput from '#lib/components/TagInput.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { relative } from '#lib/app/when.ts';
    import { choosePicture } from '#lib/editors/files/file-dialog.svelte.ts';
    import AddressList from './AddressList.svelte';
    import ContactAvatar from './ContactAvatar.svelte';
    import LabelledList from './LabelledList.svelte';
    import { bookColour, findBook, writableBooks, type Contact, type ContactFields } from './contacts.svelte.ts';

    interface Props {
        c:      Contact;
        onsave: (fields: ContactFields, name: string) => void;
        /** The notes and history too: off in the Contact editor, whose body shows them. */
        full?:  boolean;
    }

    let { c, onsave, full = true }: Props = $props();

    const book = $derived(findBook(c.address_book));
    const locked = $derived(!!book?.read_only);

    const save = (fields: ContactFields, name: string) => onsave(fields, name);

    // A field's change is sent as it's left. A reload, or another contact shown, leaves the one
    // being typed in as well, so it's left first and its change is sent (QA-38).
    let root = $state<HTMLElement>();
    function leave() {
        const at = document.activeElement;
        if (at instanceof HTMLElement && root?.contains(at)) at.blur();
    }
    $effect(() => {
        window.addEventListener('pagehide', leave);
        return () => {
            leave();
            window.removeEventListener('pagehide', leave);
        };
    });
    const text = (e: Event) => (e.currentTarget as HTMLInputElement).value;
    const stop = (e: KeyboardEvent) => {
        e.stopPropagation();
        if (e.key === 'Enter' && (e.currentTarget as HTMLElement).tagName === 'INPUT') (e.currentTarget as HTMLInputElement).blur();
    };
    const changed = (field: 'name' | 'given' | 'family' | 'organization' | 'title' | 'notes' | 'birthday' | 'anniversary', name: string) => (e: Event) => {
        const v = field === 'notes' ? text(e) : text(e).trim();
        if (v !== c[field]) save({ [field]: v }, name);
    };

    /** A date picked keeps a birthday without its year so, as `--MM-DD`. */
    function picked(field: 'birthday' | 'anniversary', d: Date | undefined, name: string) {
        if (!d) return;
        const v = c[field].startsWith('--') ? `--${iso_day(d).slice(5)}` : iso_day(d);
        if (v !== c[field]) save({ [field]: v }, name);
    }
    const shownDate = (v: string) => (v ? parse_day(v.startsWith('--') ? `2000${v.slice(1)}` : v) : undefined);

    function photo() {
        choosePicture({ title: t('Contact Photo'), action: t('Choose'), onpick: (path) => save({ photo: path }, t('Change Photo')) });
    }

    const books = $derived(writableBooks().map((b) => ({ value: b.id, label: b.name, icon: b.icon || 'lucide:book-user', icon_colour: bookColour(b) })));

</script>

<div class="cs" bind:this={root}>
    <div class="cs-top">
        <ContactAvatar contact={c} size="var(--size-3xl)" />
        <div class="cs-photo">
            <Button size="xs" compact variant="ghost" icon="lucide:image" disabled={locked} onclick={photo}>{c.has_photo ? t('Change Photo') : t('Add Photo')}</Button>
            {#if c.has_photo}
                <Button size="xs" compact variant="ghost" icon="lucide:x" disabled={locked} onclick={() => save({ photo: '' }, t('Remove Photo'))}>{t('Remove')}</Button>
            {/if}
        </div>
    </div>
    {#if c.not_synced}
        <div class="cs-hint" data-tooltip={tip('Changed here and not yet sent to its server; it’s tried again until it goes')}><Icon icon="lucide:cloud-off" size="0.8rem" colour="currentColor" /> {t('Not Synced')}</div>
    {/if}
    {#if locked}
        <div class="cs-hint"><Icon icon="lucide:lock" size="0.8rem" colour="currentColor" /> {t('Its server lets this address book only be read.')}</div>
    {/if}
    <div data-field="name"><TextField compact label={t('Name')} value={c.name} disabled={locked} onchange={changed('name', t('Rename Contact'))} onkeydown={stop} /></div>
    <div class="cs-pair">
        <TextField compact label={t('Given')} value={c.given} disabled={locked} onchange={changed('given', t('Rename Contact'))} onkeydown={stop} />
        <TextField compact label={t('Family', null, 'person')} value={c.family} disabled={locked} onchange={changed('family', t('Rename Contact'))} onkeydown={stop} />
    </div>

    <div class="cs-heading">{t('Email')}</div>
    <div data-field="emails"><LabelledList kind="emails" entries={c.emails} disabled={locked} onchange={(emails) => save({ emails }, t('Change Email Addresses'))} /></div>
    <div class="cs-heading">{t('Phone')}</div>
    <div data-field="phones"><LabelledList kind="phones" entries={c.phones} disabled={locked} onchange={(phones) => save({ phones }, t('Change Phone Numbers'))} /></div>
    <div class="cs-heading">{t('Address')}</div>
    <div data-field="addresses"><AddressList entries={c.addresses} disabled={locked} onchange={(addresses) => save({ addresses }, t('Change Addresses'))} /></div>

    <div class="cs-heading">{t('Work')}</div>
    <div data-field="work"><TextField compact label={t('Organization')} value={c.organization} disabled={locked} onchange={changed('organization', t('Change Organization'))} onkeydown={stop} /></div>
    <TextField compact label={t('Job Title')} value={c.title} disabled={locked} onchange={changed('title', t('Change Job Title'))} onkeydown={stop} />

    <div class="cs-heading">{t('Dates')}</div>
    <div class="cs-date" data-field="birthday">
        <TextField compact label={t('Birthday')} value={c.birthday} disabled={locked} placeholder={t('YYYY-MM-DD, or --MM-DD')} onchange={changed('birthday', t('Change Birthday'))} onkeydown={stop} />
        <DatePicker compact icon_only aria_label={t('Pick the birthday')} value={shownDate(c.birthday)} disabled={locked} onselect={(d) => picked('birthday', d, t('Change Birthday'))} />
    </div>
    <div class="cs-date" data-field="anniversary">
        <TextField compact label={t('Anniversary')} value={c.anniversary} disabled={locked} placeholder={t('YYYY-MM-DD, or --MM-DD')} onchange={changed('anniversary', t('Change Anniversary'))} onkeydown={stop} />
        <DatePicker compact icon_only aria_label={t('Pick the anniversary')} value={shownDate(c.anniversary)} disabled={locked} onselect={(d) => picked('anniversary', d, t('Change Anniversary'))} />
    </div>

    <div class="cs-heading">{t('More')}</div>
    <TextArea compact label={t('Websites')} value={c.websites.join('\n')} disabled={locked} rows={2} placeholder={t('One web address a line')}
        onchange={(e) => { const w = text(e).split('\n').map((x) => x.trim()).filter(Boolean); if (w.join('\n') !== c.websites.join('\n')) save({ websites: w }, t('Change Websites')); }} />
    <div data-field="groups"><TagInput compact window_undo label={t('Groups')} value={c.groups} disabled={locked} onchange={(groups) => save({ groups }, t('Change Groups'))} /></div>
    {#if full}
        <TextArea compact label={t('Notes')} value={c.notes} disabled={locked} rows={4} onchange={changed('notes', t('Change Notes'))} />
    {/if}
    {#if !locked && books.length > 1}
        <div data-field="address_book"><Select compact label={t('Address Book')} options={books} value={c.address_book} onchange={(o) => o && o.value !== c.address_book && save({ address_book: o.value }, t('Move Contact'))} /></div>
    {:else if book}
        <div class="cs-hint" translate="no"><Icon icon={book.icon || 'lucide:book-user'} size="0.8rem" colour={bookColour(book)} /> {book.name}</div>
    {/if}

    {#if full && c.history.length}
        <div class="cs-heading">{t('History')}</div>
        {#each c.history as h, i (i)}
            <div class="cs-change"><div>{engineText(h.text, h.said, t.engine)}</div><div class="cs-hint">{h.by?.text ? t('{who} · {when}', { who: h.by.text === 'you' ? t('You') : h.by.text, when: relative(h.at) }) : relative(h.at)}</div></div>
        {/each}
    {/if}
</div>

<style>

    .cs {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        padding:        var(--space-sm);
    }

    .cs-top { display: flex; align-items: center; gap: var(--space-sm); }
    .cs-photo { display: flex; flex-direction: column; align-items: flex-start; }
    .cs-pair { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: var(--space-xs); }
    .cs-date { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: var(--space-2xs); align-items: center; }

    .cs-heading {
        margin-top:  var(--space-sm);
        color:       var(--colour-text-secondary);
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-medium);
    }

    .cs-change { font-size: var(--font-size-sm); }
    .cs-hint { color: var(--colour-text-tertiary); font-size: var(--font-size-xs); }

</style>
