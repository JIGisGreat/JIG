<!-- The Contacts editor's list (docs/editors/contacts.md#layout): a row each, by the name shown or
     closest first while searching, with the photo or initials, name, first email address and
     phone number, and organization, under the headings of their sections when grouped
     (`contact-sections.ts`); only the rows in view are drawn, their contacts asked for as they
     come into view and drawn by name and organization until then. Selected as every list's are;
     dragged onto an address book or a group, what's selected goes with it. As Cards, the
     contacts are ContactCards.svelte's instead. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import Icon from '#lib/components/Icon.svelte';
    import VirtualList from '#lib/components/VirtualList.svelte';
    import ContactAvatar from './ContactAvatar.svelte';
    import ContactCards from './ContactCards.svelte';
    import ContactSectionHeading from './ContactSectionHeading.svelte';
    import { showContactPage } from './contact-space.ts';
    import type { Listed } from './contact-listing.ts';
    import { contactContext } from './contacts-menus.ts';
    import type { ContactsView } from './contacts-view.svelte.ts';
    import type { Entry } from './contact-sections.ts';

    interface Props {
        cv: ContactsView;
    }

    let { cv }: Props = $props();

    let list: VirtualList<Entry<Listed>> | undefined = $state();
    let box: HTMLDivElement | undefined = $state();

    // The one shown is brought into view when it changes (Up, Down, a new contact, its name) or
    // how the contacts are shown does, and never just because they were asked for again.
    let revealed = '';
    $effect(() => {
        const id = cv.space.selected;
        if (!id) {
            revealed = '';
            return;
        }
        const { space, display, columns, group_by } = cv;
        const shown = JSON.stringify([id, cv.by_id.get(id)?.name, space.book, space.group, space.query, display, columns, group_by]);
        const at = cv.entries.findIndex((e) => e.row?.id === id || e.cards?.some((c) => c.id === id));
        // Not listed yet (the list just opened, a section closed): when it is.
        if (at < 0 || !list || shown === revealed) return;
        revealed = shown;
        untrack(() => list?.reveal(at));
    });

    // As Cards, how many fit across: 16rem for each, its gap included.
    $effect(() => {
        if (!box || cv.display !== 'cards') return;
        const el = box;
        const fit = () => {
            const rem = parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
            const across = Math.max(1, Math.floor(el.clientWidth / (16 * rem)));
            if (across !== untrack(() => cv.columns)) cv.columns = across;
        };
        const seen = new ResizeObserver(fit);
        seen.observe(el);
        fit();
        return () => seen.disconnect();
    });

</script>

<!-- svelte-ignore a11y_click_events_have_key_events -->
<div class="cr" bind:this={box} role="listbox" tabindex="-1" aria-label={t('Contacts')} aria-multiselectable="true"
    onclick={(e) => { if (e.target === e.currentTarget) cv.pk.selectAll(false); }}>
    {#if cv.loaded && !cv.rows.length}
        <div class="cr-empty">
            {#if cv.space.query.trim()}{t('No contacts match.')}
            {:else if cv.space.group}{t('No contacts in this group.')}
            {:else}{t('No contacts yet. New makes one; Import… reads a .vcf file.')}{/if}
        </div>
    {/if}
    <!-- Made again for the other display, so neither's heights are guessed from the other's. -->
    {#key cv.display}
    <VirtualList bind:this={list} items={cv.entries} key={(e) => e.key} estimate={cv.display === 'cards' ? 150 : 52}
        onview={(first, end) => untrack(() => cv.view(first, end))}>
        {#snippet children(e)}
            {#if e.section}
                <ContactSectionHeading {cv} section={e.section} />
            {:else if e.cards}
                <ContactCards {cv} cards={e.cards} />
            {:else if e.row}
                {@const c = cv.shown(e.row)}
                <!-- svelte-ignore a11y_click_events_have_key_events -->
                <div class="cr-row" class:is-selected={cv.pk.marked.has(c.id)} role="option" aria-selected={cv.pk.marked.has(c.id)} tabindex="-1"
                    data-contact={c.id} draggable="true"
                    onclick={(e) => cv.click(e, c.id)}
                    ondblclick={() => void showContactPage(c.id)}
                    oncontextmenu={(e) => contactContext(cv, c, e)}
                    ondragstart={(e) => cv.drag(e, c)}>
                    <ContactAvatar contact={c} />
                    <div class="cr-name" translate="no">{c.name || t('(No name)')}</div>
                    <div class="cr-cell" translate="no"><span dir="ltr">{c.emails[0]?.value ?? ''}</span></div>
                    <div class="cr-cell cr-narrow" translate="no"><span dir="ltr">{c.phones[0]?.value ?? ''}</span></div>
                    <div class="cr-cell cr-narrow" translate="no">{c.organization}</div>
                    <div class="cr-mark">
                        {#if c.not_synced}<span role="img" aria-label={t('Not Synced')} data-tooltip={t('Changed here and not yet sent to its server')}><Icon icon="lucide:cloud-off" size="0.8rem" colour="currentColor" /></span>{/if}
                    </div>
                </div>
            {/if}
        {/snippet}
    </VirtualList>
    {/key}
</div>

<style>

    .cr {
        container-type: inline-size;
        flex:       1;
        min-height: 0;
        overflow-y: auto;
        padding:    var(--space-xs);
    }

    .cr-row {
        display:               grid;
        grid-template-columns: auto minmax(8rem, 2fr) minmax(0, 2fr) minmax(0, 1.4fr) minmax(0, 1.4fr) 1rem;
        align-items:           center;
        gap:                   var(--space-sm);
        min-height:            calc(var(--size-xl) + var(--space-sm));
        padding:               var(--space-xs) var(--space-sm);
        border-radius:         var(--radius-sm);
        border-bottom:         1px solid var(--colour-border-default);
        color:                 var(--colour-text-secondary);
        cursor:                default;
        outline:               none;
    }

    .cr-row:hover { background: var(--colour-state-hover); }

    .cr-row.is-selected {
        background: var(--colour-state-highlight);
        color:      var(--colour-text-primary);
    }

    .cr-name, .cr-cell {
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .cr-name { color: var(--colour-text-primary); }
    .cr-cell { font-size: var(--font-size-sm); }
    .cr-mark { display: flex; color: var(--colour-text-tertiary); }

    .cr-empty {
        padding:    var(--space-xl);
        color:      var(--colour-text-tertiary);
        text-align: center;
    }

    @container (max-width: 40rem) {
        .cr-row { grid-template-columns: auto minmax(0, 1fr) minmax(0, 1fr) 1rem; }
        .cr-narrow { display: none; }
    }

</style>
