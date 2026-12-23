<!-- The tray's pop-up (docs/editors/window/tray.md): the day written out with Do Not
     Disturb under it, a month with a dot on each day that has events (a day clicked shows it in a
     Calendar editor), then the notifications, newest first, each opened or dismissed, and Clear
     All. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import CalendarMonth from '#lib/components/CalendarMonth.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import { interfacePrefs } from '#lib/app/interface.svelte.ts';
    import { editorArea } from '#lib/app/open-editor.svelte.ts';
    import { relative } from '#lib/app/when.ts';
    import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { day_ts, iso_day } from '#lib/utils/calendar.ts';
    import { dayText } from './clock.ts';
    import { dismissNotices, noticeIcon, noticeText, openNotice, tray } from './tray.svelte.ts';

    interface Props {
        now: Date;
    }

    let { now }: Props = $props();

    let year = $state(new Date().getFullYear());
    let month = $state(new Date().getMonth());
    let dotted = $state(new Set<number>());

    // The month's days with events, asked for as it's shown.
    $effect(() => {
        const from = new Date(year, month, 1), to = new Date(year, month + 1, 1);
        let gone = false;
        void (async () => {
            const { agenda } = await import('#lib/editors/calendar/calendar.svelte.ts');
            const items = await agenda(iso_day(from), iso_day(to));
            if (gone || !items) return;
            const days = new Set<number>();
            for (const i of items) {
                if (i.kind !== 'event') continue;
                const end = new Date(`${i.end.slice(0, 10)}T00:00`);
                // An all-day event's end is the day after its last.
                if (i.all_day) end.setDate(end.getDate() - 1);
                for (const d = new Date(`${i.start.slice(0, 10)}T00:00`); d <= end && d < to; d.setDate(d.getDate() + 1)) days.add(day_ts(d));
            }
            dotted = days;
        })();
        return () => { gone = true; };
    });

    async function show_day(day: Date) {
        tray.open = false;
        const [{ calendarSpace }, area] = await Promise.all([import('#lib/editors/calendar/calendar-view.svelte.ts'), editorArea('calendar')]);
        if (area) calendarSpace(area).date = iso_day(day);
    }

</script>

<div class="tp win-chrome">
    <div class="tp-head">
        <div class="tp-day">{dayText(now, locale())}</div>
        <div class="tp-calm" data-tooltip={tip('No toasts or desktop notifications but errors, warnings and agents’ questions; notifications are still listed here')}>
            <Switch compact label={t('Do Not Disturb')} checked={interfacePrefs.do_not_disturb} onchange={(v) => { interfacePrefs.do_not_disturb = v; }} />
        </div>
    </div>

    <CalendarMonth bind:year bind:month compact {dotted} onpick={(d) => void show_day(d)} />

    <div class="tp-list-head">
        <div class="tp-title">{t('Notifications')}</div>
        {#if tray.list.length}
            <Button size="xs" variant="ghost" onclick={() => void dismissNotices()}>{t('Clear All')}</Button>
        {/if}
    </div>
    <div class="tp-list">
        {#each tray.list as n (n.id)}
            {@const said = noticeText(n)}
            <div class="tp-row">
                <button type="button" class="tp-open" onclick={() => void openNotice(n)}>
                    <span class="tp-icon"><Icon icon={noticeIcon(n)} size="0.9rem" colour="currentColor" /></span>
                    <span class="tp-text">
                        <span class="tp-what" translate="no">{said.title}</span>
                        {#if said.detail}<span class="tp-detail" translate="no">{said.detail}</span>{/if}
                    </span>
                    <span class="tp-when">{relative(n.at)}</span>
                </button>
                <Button size="xs" variant="ghost" icon="lucide:x" aria_label={t('Dismiss')} tooltip={tip('Dismiss')} onclick={() => void dismissNotices([n.id])} />
            </div>
        {:else}
            <div class="tp-empty">{t('No notifications')}</div>
        {/each}
    </div>
</div>

<style>

    /* Portaled with the Popover, outside the window's fonts. */
    .tp {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        font-family:    var(--font-family-body);
    }

    /* The day centred, Do Not Disturb under it. */
    .tp-head {
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-xs);
    }

    .tp-day {
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-primary);
    }

    .tp-list-head {
        display:         flex;
        align-items:     center;
        justify-content: space-between;
        padding-top:     var(--space-xs);
        border-top:      var(--border-width-sm) solid var(--colour-border-default);
    }

    .tp-title {
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-secondary);
    }

    .tp-list {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
        max-height:     20rem;
        overflow-y:     auto;
    }

    .tp-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
    }

    .tp-open {
        all:           unset;
        box-sizing:    border-box;
        display:       flex;
        flex:          1;
        align-items:   flex-start;
        gap:           var(--space-xs);
        min-width:     0;
        padding:       var(--space-xs);
        border-radius: var(--radius-sm);
        cursor:        pointer;
    }

    .tp-open:hover         { background: var(--colour-state-hover); }
    .tp-open:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .tp-icon { display: inline-flex; padding-top: 0.1rem; color: var(--colour-accent); }

    .tp-text {
        display:        flex;
        flex:           1;
        flex-direction: column;
        min-width:      0;
    }

    .tp-what, .tp-detail {
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

    .tp-what   { font-size: var(--font-size-xs); color: var(--colour-text-primary); }
    .tp-detail { font-size: var(--font-size-2xs); color: var(--colour-text-secondary); }
    .tp-when   { flex: none; font-size: var(--font-size-2xs); color: var(--colour-text-tertiary); }

    .tp-empty {
        padding:    var(--space-md) 0;
        text-align: center;
        font-size:  var(--font-size-xs);
        color:      var(--colour-text-tertiary);
    }

</style>
