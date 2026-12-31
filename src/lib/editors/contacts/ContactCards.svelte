<!-- One row of the Contacts editor's cards (docs/editors/contacts.md#grouped-and-as-cards): as many
     as fit across (`ContactsView.columns`), so the list draws the cards a row at a time. A card
     each: the photo or initial, the name, job title and organization when set, the first email
     address and phone number, and Open. Selected, opened and dragged as the list's rows are. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import ContactAvatar from './ContactAvatar.svelte';
    import { showContactPage } from './contact-space.ts';
    import type { Listed } from './contact-listing.ts';
    import { contactContext } from './contacts-menus.ts';
    import type { ContactsView } from './contacts-view.svelte.ts';

    interface Props {
        cv:    ContactsView;
        cards: Listed[];
    }

    let { cv, cards }: Props = $props();

</script>

<div class="cc" style:--across={cv.columns}>
    {#each cards as listed (listed.id)}
        {@const c = cv.shown(listed)}
        {@const role = [c.title, c.organization].filter((x) => x.trim()).join(' · ')}
        <!-- svelte-ignore a11y_click_events_have_key_events -->
        <div class="cc-card" class:has-bg={cv.card_backgrounds} class:is-selected={cv.pk.marked.has(c.id)} role="option" aria-selected={cv.pk.marked.has(c.id)} tabindex="-1"
            data-contact={c.id} draggable="true"
            onclick={(e) => cv.click(e, c.id)}
            ondblclick={() => void showContactPage(c.id)}
            oncontextmenu={(e) => contactContext(cv, c, e)}
            ondragstart={(e) => cv.drag(e, c)}>
            <div class="cc-top">
                <ContactAvatar contact={c} size="var(--size-3xl)" />
                <div class="cc-who">
                    <div class="cc-name" translate="no">{c.name || t('(No name)')}</div>
                    {#if role}<div class="cc-line" translate="no">{role}</div>{/if}
                </div>
                {#if c.not_synced}
                    <div class="cc-mark" role="img" aria-label={t('Not Synced')} data-tooltip={t('Changed here and not yet sent to its server')}><Icon icon="lucide:cloud-off" size="0.8rem" colour="currentColor" /></div>
                {/if}
            </div>
            <div class="cc-line cc-detail" translate="no">
                {#if c.emails[0]}<Icon icon="lucide:mail" size="0.8rem" colour="currentColor" /><span dir="ltr">{c.emails[0].value}</span>{/if}
            </div>
            <div class="cc-line cc-detail" translate="no">
                {#if c.phones[0]}<Icon icon="lucide:phone" size="0.8rem" colour="currentColor" /><span dir="ltr">{c.phones[0].value}</span>{/if}
            </div>
            <div class="cc-actions">
                <Button size="xs" compact variant="ghost" icon="lucide:square-user" tooltip={tip('Show it in a Contact editor')} onclick={(e: MouseEvent) => { e.stopPropagation(); void showContactPage(c.id); }}>{t('Open')}</Button>
            </div>
        </div>
    {/each}
</div>

<style>

    .cc {
        display:               grid;
        grid-template-columns: repeat(var(--across), minmax(0, 1fr));
        gap:                   var(--space-sm);
        padding-block:         calc(var(--space-sm) / 2);
    }

    .cc-card {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        min-width:      0;
        padding:        var(--space-sm);
        border:         1px solid var(--colour-border-default);
        border-radius:  calc(var(--radius-md) * var(--list-item-roundness));
        color:          var(--colour-text-secondary);
        cursor:         default;
        outline:        none;
        user-select:    none;
    }

    /* A background of the design system's surface, readable in light and dark over a picture or an effect. */
    .cc-card.has-bg { background: var(--colour-bg-surface); }

    .cc-card.has-bg:hover { background: linear-gradient(var(--colour-state-hover), var(--colour-state-hover)), var(--colour-bg-surface); }

    .cc-card:hover { background: var(--colour-state-hover); }

    .cc-card.is-selected,
    .cc-card.is-selected:hover { background: var(--colour-list-item-inner-selected); color: var(--colour-list-item-text-selected); }

    .cc-top {
        display:     flex;
        align-items: center;
        gap:         var(--space-sm);
        min-width:   0;
        margin-bottom: var(--space-2xs);
    }

    .cc-who {
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-width:      0;
    }

    .cc-name, .cc-line {
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .cc-name {
        color:       var(--colour-text-primary);
        font-size:   var(--font-size-md);
        font-weight: var(--font-weight-semibold);
    }

    .is-selected .cc-name { color: inherit; }

    .cc-line { font-size: var(--font-size-sm); }

    /* Kept when empty, so every card is the same height. */
    .cc-detail {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        min-height:  calc(var(--font-size-sm) * 1.5);
    }

    .cc-mark {
        display:   flex;
        align-self: flex-start;
        color:     var(--colour-text-tertiary);
    }

    .cc-actions {
        display:         flex;
        justify-content: flex-end;
    }

</style>
