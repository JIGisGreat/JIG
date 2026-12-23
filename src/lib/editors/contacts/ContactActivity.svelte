<!-- The Contact editor's Activity (docs/editors/contact.md#layout): the latest mail from, to or
     copied to their addresses, each opening in a Mail editor, and the events they're the
     organizer of or invited to, coming then past, a series once at its nearest occurrence, each
     opening in an Event editor. Read through Find Messages' Address and List Events' Attendee
     (a series' first or last occurrence only), again as mail and events change while it's open. -->
<script lang="ts">

    import { untrack } from 'svelte';

    import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';

    import { iso_day } from '#lib/utils/calendar.ts';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import { eventsWith, onAgendaChange, wall, type CalendarEvent } from '#lib/editors/calendar/calendar.svelte.ts';
    import { showEventPage } from '#lib/editors/calendar/event-space.ts';
    import { findMessages, onMailChange, type MailMessage } from '#lib/editors/mail/mail.svelte.ts';
    import { showMessage } from '#lib/editors/mail/mail-space.ts';

    interface Props {
        /** The contact's email addresses. */
        emails:   string[];
        open:     boolean;
        ontoggle: (open: boolean) => void;
    }

    let { emails, open, ontoggle }: Props = $props();

    /** How many of each are shown. */
    const SHOWN = 8;
    /** How far back and on events are looked for, in days. */
    const PAST_DAYS = 730;
    const COMING_DAYS = 365;

    let mail = $state.raw<MailMessage[]>([]);
    let coming = $state.raw<CalendarEvent[]>([]);
    let past = $state.raw<CalendarEvent[]>([]);
    let loaded = $state(false);

    const key = $derived(emails.map((e) => e.trim().toLowerCase()).filter(Boolean).join(','));
    const mine = $derived(new Set(key.split(',')));

    /** When an event ends: an all-day one, which has no time, at the end of its last day. */
    function ends(e: CalendarEvent): number {
        if (!e.all_day) return Date.parse(e.end_at);
        const last = wall(e.end || e.start);
        return new Date(last.getFullYear(), last.getMonth(), last.getDate() + 1).getTime();
    }

    /** Whether what's shown is out of date: asked for again only while the section is open. */
    let stale = $state(true);
    let asked = 0;
    async function load(): Promise<void> {
        const n = ++asked;
        stale = false;
        if (!key) {
            mail = coming = past = [];
            loaded = true;
            return;
        }
        const day = 86_400_000;
        const now = Date.now();
        const at = new Date(now).toISOString();
        const who = key.split(',');
        // A series once: its next occurrence, and its last one before now.
        const [m, next, before] = await Promise.all([
            findMessages({ accounts: [], folder: '', address: key }, SHOWN),
            eventsWith(who, at, iso_day(new Date(now + COMING_DAYS * day)), 'first'),
            eventsWith(who, iso_day(new Date(now - PAST_DAYS * day)), at, 'last')
        ]);
        if (n !== asked) return;
        mail = m ?? [];
        coming = (next ?? []).filter((e) => ends(e) >= now).slice(0, SHOWN);
        past = (before ?? []).filter((e) => ends(e) < now).reverse().slice(0, SHOWN);
        loaded = true;
    }

    $effect(() => {
        void key;
        untrack(() => {
            mail = coming = past = [];
            loaded = false;
            stale = true;
        });
    });

    $effect(() => {
        if (open && stale) untrack(() => void load());
    });

    // Mail syncing and events changing, a moment after the last change: out of date, and asked
    // for again at once if the section is open.
    $effect(() => {
        let pending: ReturnType<typeof setTimeout> | undefined;
        const later = () => {
            clearTimeout(pending);
            pending = setTimeout(() => (stale = true), 500);
        };
        const offMail = onMailChange(later);
        const offEvents = onAgendaChange(later);
        return () => {
            clearTimeout(pending);
            offMail();
            offEvents();
        };
    });

    const fromThem = (m: MailMessage) => mine.has(m.from.address.toLowerCase());
    const dated = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString(locale(), { day: 'numeric', month: 'short', year: 'numeric' }) : '');

    function when(e: CalendarEvent): string {
        return e.all_day
            ? wall(e.start).toLocaleDateString(locale(), { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' })
            : new Date(e.start_at).toLocaleString(locale(), { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric', hour: 'numeric', minute: '2-digit' });
    }

</script>

{#snippet events(list: CalendarEvent[], heading: string)}
    {#if list.length}
        <div class="ca-heading">{heading}</div>
        {#each list as e (e.id)}
            <button type="button" class="ca-row" data-tooltip={tip('Open it in an Event editor')} onclick={() => void showEventPage(e.id)}>
                <Icon icon={e.repeating ? 'lucide:calendar-sync' : 'lucide:calendar'} size="0.9rem" colour="var(--colour-text-tertiary)" />
                <span class="ca-grow" translate="no">{e.title || t('(No title)')}</span>
                <span class="ca-hint">{when(e)}</span>
            </button>
        {/each}
    {/if}
{/snippet}

<CollapsibleSection title={t('Activity')} description={tip('Mail with them and events with them, from what JIG has synced')} {open} {ontoggle}>
    {#if !key}
        <div class="ca-hint">{t('With an email address, their mail and events show here.')}</div>
    {:else if loaded && !mail.length && !coming.length && !past.length}
        <div class="ca-hint">{t('No mail or events with them yet.')}</div>
    {:else}
        <div class="ca-rows">
            {#if mail.length}
                <div class="ca-heading">{t('Mail')}</div>
                {#each mail as m (m.id)}
                    {@const from = fromThem(m)}
                    <button type="button" class="ca-row" data-tooltip={tip('Open it in a Mail editor')} onclick={() => void showMessage(m)}>
                        <span class="ca-icon" role="img" aria-label={from ? t('From them') : t('To them')}>
                            <Icon icon={from ? 'lucide:mail' : 'lucide:send'} size="0.9rem" colour="var(--colour-text-tertiary)" />
                        </span>
                        <span class="ca-grow" class:ca-unread={!m.read} translate="no">{m.subject || t('(No subject)')}</span>
                        <span class="ca-hint">{dated(m.date)}</span>
                    </button>
                {/each}
            {/if}
            {@render events(coming, t('Coming'))}
            {@render events(past, t('Past'))}
        </div>
    {/if}
</CollapsibleSection>

<style>

    .ca-rows {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
    }

    .ca-heading {
        margin-top:  var(--space-xs);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-secondary);
    }

    .ca-heading:first-child { margin-top: 0; }

    .ca-row {
        all:           unset;
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        min-height:    var(--control-compact-height);
        padding:       0 var(--space-2xs);
        border-radius: var(--radius-sm);
        cursor:        pointer;
    }

    .ca-row:hover { background: var(--colour-state-hover); }
    .ca-row:focus-visible { box-shadow: var(--shadow-focus-ring); }
    .ca-icon { display: flex; }

    .ca-grow {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
        color:         var(--colour-text-primary);
    }

    .ca-unread { font-weight: var(--font-weight-semibold); }

    .ca-hint {
        flex-shrink: 0;
        color:       var(--colour-text-tertiary);
    }

</style>
