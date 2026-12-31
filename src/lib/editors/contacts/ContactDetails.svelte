<!-- The Contact editor's Details (docs/editors/contact.md#layout): email addresses, each writing
     to it in a Mail editor; phone numbers as `tel:` links (an address's or number's text acts, the
     rest of its row edits it in the sidebar); addresses, each with its label; the
     birthday with the age they turn next, and the anniversary; websites, opening in the browser. -->
<script lang="ts">

    import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';

    import type { EditField } from '#lib/app/edit-in-sidebar.ts';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import { writeTo } from '#lib/editors/mail/mail-space.ts';
    import { peopleText } from '#lib/editors/mail/writing.svelte.ts';
    import { nextDate } from './contact-dates.ts';
    import { labelName } from './labels.ts';
    import type { Contact, PostalAddress } from './contacts.svelte.ts';

    interface Props {
        c:        Contact;
        open:     boolean;
        ontoggle: (open: boolean) => void;
        /** A detail clicked is edited in the sidebar (`edit-in-sidebar.ts`); an email address, a phone number or a website's own text is a link that acts instead. */
        edit:     EditField;
    }

    let { c, open, ontoggle, edit }: Props = $props();

    const lines = (a: PostalAddress) => [a.street, [a.city, a.region, a.postcode].filter(Boolean).join(' '), a.country].filter(Boolean);
    const day = (d: Date) => d.toLocaleDateString(locale(), { weekday: 'short', day: 'numeric', month: 'long' });

    /** The date as it's kept, in words: with its year when it has one. */
    function written(value: string): string {
        const m = /^(\d{4}|--)-?(\d{2})-(\d{2})$/.exec(value.trim());
        if (!m) return value;
        const year = m[1] === '--' ? 2000 : Number(m[1]);
        const d = new Date(year, Number(m[2]) - 1, Number(m[3]));
        return d.toLocaleDateString(locale(), m[1] === '--' ? { day: 'numeric', month: 'long' } : { day: 'numeric', month: 'long', year: 'numeric' });
    }

    function birthday(value: string): string {
        const n = nextDate(value, new Date());
        if (!n) return '';
        if (n.years === null) return n.days ? t(['In {n} day, on {date}', 'In {n} days, on {date}'], { n: n.days, date: day(n.on) }) : t('Today');
        return n.days
            ? t(['Turns {age} in {n} day, on {date}', 'Turns {age} in {n} days, on {date}'], { age: n.years, n: n.days, date: day(n.on) })
            : t('Turns {age} today', { age: n.years });
    }

    function anniversary(value: string): string {
        const n = nextDate(value, new Date());
        if (!n) return '';
        if (n.years === null) return n.days ? t(['In {n} day, on {date}', 'In {n} days, on {date}'], { n: n.days, date: day(n.on) }) : t('Today');
        return n.days ? t(['{n} year on {date}', '{n} years on {date}'], { n: n.years, date: day(n.on) }) : t(['{n} year today', '{n} years today'], { n: n.years });
    }

    const empty = $derived(!c.emails.length && !c.phones.length && !c.addresses.length && !c.birthday && !c.anniversary && !c.websites.length);

</script>

{#snippet row(icon: string, label: string)}
    <div class="cd-icon" role="img" aria-label={label} data-tooltip={label}><Icon {icon} size="0.9rem" colour="var(--colour-text-tertiary)" /></div>
{/snippet}

<CollapsibleSection title={t('Details')} {open} {ontoggle}>
    {#if empty}
        <div class="cd-hint">{t('No details yet. Its fields are in the sidebar (N).')}</div>
    {/if}
    <div class="cd-rows">
        {#each c.emails as e, i (i)}
            <div class="cd-row" {@attach edit('emails')}>
                {@render row('lucide:mail', t('Email'))}
                <button type="button" class="cd-link" data-tooltip={tip('Write to this address in a Mail editor')}
                    onclick={() => void writeTo(peopleText([{ name: c.name, address: e.value }]))}><span translate="no" dir="ltr">{e.value}</span></button>
                <div class="cd-hint" translate="no">{labelName(e.label)}</div>
            </div>
        {/each}
        {#each c.phones as p, i (i)}
            <div class="cd-row" {@attach edit('phones')}>
                {@render row('lucide:phone', t('Phone'))}
                <a class="cd-link" href={`tel:${p.value.replace(/[^\d+#*,;]/g, '')}`} data-tooltip={tip('Call it with what your system calls with')}><span translate="no" dir="ltr">{p.value}</span></a>
                <div class="cd-hint" translate="no">{labelName(p.label)}</div>
            </div>
        {/each}
        {#each c.addresses as a, i (i)}
            <div class="cd-row cd-top" {@attach edit('addresses')}>
                {@render row('lucide:map-pin', t('Address'))}
                <div class="cd-text" translate="no">{#each lines(a) as l, n (n)}<div>{l}</div>{/each}</div>
                <div class="cd-hint" translate="no">{labelName(a.label)}</div>
            </div>
        {/each}
        {#if c.birthday}
            <div class="cd-row" {@attach edit('birthday')}>
                {@render row('lucide:cake', t('Birthday'))}
                <div class="cd-text" translate="no">{written(c.birthday)}</div>
                <div class="cd-hint">{birthday(c.birthday)}</div>
            </div>
        {/if}
        {#if c.anniversary}
            <div class="cd-row" {@attach edit('anniversary')}>
                {@render row('lucide:heart', t('Anniversary'))}
                <div class="cd-text" translate="no">{written(c.anniversary)}</div>
                <div class="cd-hint">{anniversary(c.anniversary)}</div>
            </div>
        {/if}
        {#each c.websites as w, i (i)}
            <div class="cd-row">
                {@render row('lucide:globe', t('Website'))}
                <a class="cd-link" href={/^https?:\/\//i.test(w) ? w : `https://${w}`} target="_blank" rel="noopener noreferrer"><span translate="no">{w}</span></a>
            </div>
        {/each}
    </div>
</CollapsibleSection>

<style>

    .cd-rows {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .cd-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        min-height:  var(--control-compact-height);
    }

    .cd-row.cd-top { align-items: flex-start; }
    .cd-icon { display: flex; }

    .cd-link, .cd-text {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        color:         var(--colour-text-primary);
    }

    /* As wide as its text, so the rest of the row edits (`edit('emails')`). */
    .cd-link {
        all:           unset;
        flex:          0 1 auto;
        margin-inline-end: auto;
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
        border-radius: var(--radius-sm);
        color:         var(--colour-text-primary);
        cursor:        pointer;
    }

    .cd-link:hover { text-decoration: underline; }
    .cd-link:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .cd-hint {
        flex-shrink: 0;
        color:       var(--colour-text-tertiary);
    }

</style>
