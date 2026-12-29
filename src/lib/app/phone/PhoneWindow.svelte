<!-- The window on a phone (docs/editors/window/phone.md), in place of the top bar, the
     workspace and the status bar: the tab shown, one editor in an area of its own, and the tab
     bar under it, with what Play Media plays above it, tapped to stop, as there's no status bar.
     An editor a phone doesn't show asks for a desktop, with Back. Its tabs are apart from the
     layout and kept in this browser (`phone.svelte.ts`). -->
<script lang="ts">

    import { tick, untrack } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import TabBar from '#lib/components/TabBar.svelte';
    import { dashboardSpace, homeDashboard } from '#lib/editors/dashboard/dashboards.svelte.ts';
    import Area from '../Area.svelte';
    import { EDITORS } from '../editors.ts';
    import { goBack } from '../open-editor.svelte.ts';
    import { playingMedia, stopMedia } from '../playing-media.svelte.ts';
    import { followKeyboard } from './keyboard.ts';
    import { closeRegion, keepPhone, phone, PHONE_EDITORS, PHONE_TABS, phoneArea, phoneSaved, type PhoneTab } from './phone.svelte.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    const shown = $derived(phoneArea(phone.tab));
    const usable = $derived(PHONE_EDITORS.has(shown.type));
    const back = $derived(shown.back?.at(-1));
    // The on-screen keyboard is up: no tab bar under what's typed (`keyboard.ts`).
    let keyboard = $state(false);

    // Home shows Home's dashboard, as the desktop's Home chose it.
    $effect(() => {
        const key = homeDashboard();
        untrack(() => {
            const home = phoneArea('home');
            if (home.type === 'dashboard' && !home.back) dashboardSpace(home).dashboard = key;
        });
    });

    // Each tab, and each editor a tab comes to, is shown with its toolbar and sidebar closed,
    // whatever it starts with or was left with: they slide in from its header.
    $effect(() => {
        void shown.id;
        void shown.type;
        void tick().then(closeRegion);
    });

    // Kept in this browser a moment after each change, never in the layout.
    $effect(() => {
        const json = phoneSaved();
        const timer = setTimeout(() => keepPhone(json), 400);
        return () => clearTimeout(timer);
    });

    // While it's drawn the page is a phone's: controls big enough to tap (`window.css`), and the
    // window kept above the on-screen keyboard (`keyboard.ts`).
    $effect(() => {
        document.documentElement.dataset.phone = '';
        const unfollow = followKeyboard((up) => (keyboard = up));
        return () => {
            unfollow();
            delete document.documentElement.dataset.phone;
        };
    });

    /** The tab shown, pressed again: back to where it started, as a phone's tab bar does. */
    function toStart(tab: string) {
        const area = phoneArea(tab as PhoneTab);
        while (area.back?.length) goBack(area);
    }

</script>

<div class="phw">
    <div class="phw-area">
        {#if usable}
            {#key shown.id}
                <Area area={shown} />
            {/key}
        {:else}
            <div class="phw-desktop" role="status">
                <Icon icon="lucide:monitor" size="2.5rem" colour="var(--colour-text-tertiary)" />
                <div class="phw-desktop-title">{t('{editor} needs a desktop', { editor: EDITORS[shown.type].label })}</div>
                <div class="phw-desktop-hint">{t('Open JIG on a wider screen to use it. On a phone, JIG has Home, Chat, Tasks, Automations and Preferences.')}</div>
                {#if back}
                    <Button icon="lucide:arrow-left" onclick={() => goBack(shown)}>{t('Back to {place}', { place: back.label })}</Button>
                {:else}
                    <Button icon="lucide:house" onclick={() => { phone.tab = 'home'; }}>{t('Go Home')}</Button>
                {/if}
            </div>
        {/if}
    </div>
    <!-- Hidden while the keyboard is up, as a phone's own apps do. -->
    {#if !keyboard}
        {#if playingMedia.phase !== 'off'}
            <button type="button" class="phw-media" aria-label={t('Stop playing')} onclick={stopMedia}>
                <Icon icon="lucide:circle-play" size="1rem" colour="currentColor" />
                <span class="phw-media-name">{#if playingMedia.phase === 'playing'}{t('Playing “{name}”', { name: playingMedia.name })}{:else}{t('Getting “{name}” ready… {percent}%', { name: playingMedia.name, percent: Math.round(playingMedia.progress * 100) })}{/if}</span>
                <Icon icon="lucide:square" size="0.9rem" colour="currentColor" />
            </button>
        {/if}
        <TabBar
            items={PHONE_TABS.map((x) => ({ value: x.id, label: x.label, icon: x.icon }))}
            active={phone.tab}
            onchange={(v) => { phone.tab = v as PhoneTab; }}
            onagain={toStart}
            aria_label={t('Places')}
        />
    {/if}
</div>

<style>

    .phw {
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-width:      0;
        min-height:     0;
    }

    .phw-area {
        display:    flex;
        flex:       1;
        min-height: 0;
    }

    .phw-area > :global(.area) { border-radius: 0; }

    .phw-media {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        padding:     var(--space-xs) var(--space-md);
        border:      none;
        border-top:  var(--border-width-sm) solid var(--colour-border-default);
        background:  var(--colour-bg-surface);
        color:       var(--colour-text-primary);
        font:        inherit;
        text-align:  start;
    }

    .phw-media-name {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

    .phw-desktop {
        display:         flex;
        flex-direction:  column;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-sm);
        flex:            1;
        padding:         var(--space-xl);
        text-align:      center;
        background:      var(--colour-bg-base);
    }

    .phw-desktop-title {
        font-size:   var(--font-size-md);
        font-weight: var(--font-weight-semibold);
    }

    .phw-desktop-hint {
        max-width: 22rem;
        color:     var(--colour-text-secondary);
    }

</style>
