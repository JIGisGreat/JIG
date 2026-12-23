<!-- The tray, at the right of the top bar (docs/editors/window/tray.md), its icons on one side
     after the project selector's: the speaker, opening the volumes, then the bell with how many
     notifications there are (its line through it under Do Not Disturb) beside the clock as
     Preferences › Interface › Tray sets it. The bell and the clock open the pop-up: the day
     written out, a month, and the notifications. -->
<script lang="ts">

    import { onDestroy, untrack } from 'svelte';
    import Badge from '#lib/components/Badge.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import Popover from '#lib/components/Popover.svelte';
    import { interfacePrefs } from '#lib/app/interface.svelte.ts';
    import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { clockText, dayText, untilTick } from './clock.ts';
    import { tray } from './tray.svelte.ts';
    import TrayPanel from './TrayPanel.svelte';
    import VolumeButton from './VolumeButton.svelte';

    let now = $state(new Date());
    let timer: ReturnType<typeof setTimeout> | undefined;

    // To the next second or minute, so it changes as the time does and not later.
    function tick(seconds: boolean) {
        const at = new Date();
        now = at;
        timer = setTimeout(() => tick(seconds), untilTick(at, { ...interfacePrefs.clock, seconds }));
    }

    $effect(() => {
        const seconds = interfacePrefs.clock.seconds;
        clearTimeout(timer);
        untrack(() => tick(seconds));
    });
    onDestroy(() => clearTimeout(timer));

    const count = $derived(tray.list.length);
    const calm = $derived(interfacePrefs.do_not_disturb);
    const label = $derived([
        dayText(now, locale()),
        count ? tip(['{n} notification', '{n} notifications'], { n: count }) : tip('No notifications'),
        calm ? tip('Do Not Disturb is on') : ''
    ].filter(Boolean).reduce((first, next) => tip('{first}. {next}', { first, next })));

</script>

<div class="tr-icons">
    <VolumeButton />
    <Popover bind:open={tray.open} align="end" width="20rem" label={t('Notifications')}>
        {#snippet trigger({ open })}
            <button type="button" class="tr" class:is-open={open} aria-label={t('Notifications')} aria-expanded={open} data-tooltip={label}>
                <span class="tr-bell">
                    <Icon icon={calm ? 'lucide:bell-off' : 'lucide:bell'} size="1em" colour="currentColor" />
                    {#if count}<span class="tr-count"><Badge type="count" colour="primary" compact {count} /></span>{/if}
                </span>
                <span class="tr-clock" translate="no">{clockText(now, interfacePrefs.clock, locale())}</span>
            </button>
        {/snippet}
        <TrayPanel {now} />
    </Popover>
</div>

<style>

    .tr-icons {
        display:     flex;
        flex:        none;
        align-items: center;
        gap:         var(--space-3xs);
    }

    .tr {
        all:           unset;
        box-sizing:    border-box;
        display:       flex;
        flex:          none;
        align-items:   center;
        gap:           var(--space-xs);
        height:        calc(var(--window-header-height) - 6px);
        padding:       0 var(--space-sm);
        border-radius: var(--radius-sm);
        font-size:     var(--font-size-xs);
        color:         var(--colour-text-secondary);
        white-space:   nowrap;
        cursor:        pointer;
    }

    .tr:hover, .tr.is-open { background: var(--colour-state-hover); color: var(--colour-text-primary); }
    .tr:focus-visible      { box-shadow: var(--shadow-focus-ring); }

    .tr-clock { font-variant-numeric: tabular-nums; }

    /* A narrow window keeps room for the workspace tabs: the bell stays, and its pop-up heads the day. */
    @container top-bar (width < 45rem) {
        .tr-clock { display: none; }
    }

    .tr-bell {
        display:     inline-flex;
        align-items: center;
        gap:         var(--space-3xs);
    }

    .tr-count { display: inline-flex; line-height: 1; }

</style>
