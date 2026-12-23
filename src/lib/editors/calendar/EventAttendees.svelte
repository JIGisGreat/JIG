<!-- The Event editor's Attendees (docs/editors/event.md#layout): the organizer, then each attendee
     as received, with what they answered: accepted, tentative, declined, or not yet; one whose
     address is a contact's is named as the contact is and opens it in a Contact editor. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';

    import Button from '#lib/components/Button.svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import { contactAddresses } from '#lib/editors/contacts/contact-addresses.svelte.ts';
    import { showContactPage } from '#lib/editors/contacts/contact-space.ts';
    import type { CalendarEvent } from './calendar.svelte.ts';

    interface Props {
        ev:       CalendarEvent;
        open:     boolean;
        ontoggle: (open: boolean) => void;
    }

    let { ev, open, ontoggle }: Props = $props();

    const ANSWERS: Record<string, { icon: string; colour: string; label: () => string }> = {
        accepted:  { icon: 'lucide:circle-check', colour: 'var(--colour-feedback-success)', label: () => t('Accepted') },
        tentative: { icon: 'lucide:circle-help', colour: 'var(--colour-feedback-warning)', label: () => t('Tentative') },
        declined:  { icon: 'lucide:circle-x', colour: 'var(--colour-feedback-error)', label: () => t('Declined') },
        delegated: { icon: 'lucide:circle-arrow-right', colour: 'var(--colour-text-secondary)', label: () => t('Delegated') }
    };
    $effect(() => contactAddresses.use());

    const answer = (s?: string) => ANSWERS[s ?? ''] ?? { icon: 'lucide:circle-dashed', colour: 'var(--colour-text-tertiary)', label: () => t('Not yet') };

</script>

{#snippet person(p: { email: string; name?: string })}
    {@const c = contactAddresses.of(p.email)}
    <div class="ee-grow" translate="no">{c?.name || p.name || p.email}{#if c?.name || p.name}<span class="ee-hint"> {p.email}</span>{/if}</div>
    {#if c && !onWall()}<Button size="xs" compact variant="ghost" icon="lucide:square-user" aria_label={t('Open in Contact Editor')} tooltip={tip('Open their contact in a Contact editor')} onclick={() => void showContactPage(c.id)} />{/if}
{/snippet}

<CollapsibleSection title={t('Attendees')} description={tip('As received, with what each answered')} {open} {ontoggle}>
    <div class="ee-rows">
        {#if ev.organizer}
            <div class="ee-row"><Icon icon="lucide:crown" size="0.9rem" colour="var(--colour-text-secondary)" />{@render person(ev.organizer)}<div class="ee-hint">{t('Organizer')}</div></div>
        {/if}
        {#each ev.attendees as a, i (i)}
            {@const st = answer(a.status)}
            <div class="ee-row">
                <div class="ee-icon" role="img" aria-label={st.label()} data-tooltip={st.label()}><Icon icon={st.icon} size="0.9rem" colour={st.colour} /></div>
                {@render person(a)}
                <div class="ee-hint">{st.label()}</div>
            </div>
        {/each}
    </div>
</CollapsibleSection>

<style>

    .ee-rows {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
    }

    .ee-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        min-height:  var(--control-compact-height);
    }

    .ee-icon { display: flex; }
    .ee-grow { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--colour-text-primary); }

    .ee-hint {
        flex-shrink: 0;
        color:       var(--colour-text-tertiary);
    }

</style>
