<!-- The tray's speaker (docs/editors/window/tray.md), beside the date: its icon says whether the
     sounds are muted, and its pop-out, centred under it as far as the window allows, has Mute
     beside its title and the volumes as full-size sliders: the master's, which every media player
     follows too, and the events' and the interactions' own while each makes sounds
     (docs/editors/window/tray.md#volumes). -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import Popover from '#lib/components/Popover.svelte';
    import Slider from '#lib/components/Slider.svelte';
    import { interfacePrefs } from '#lib/app/interface.svelte.ts';
    import { VOLUME, type SoundPrefs } from '#lib/app/sounds/prefs.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    let open = $state(false);

    const muted = $derived(interfacePrefs.sounds.mute);
    const level = $derived(interfacePrefs.sounds.volume);
    const icon = $derived(muted || !level ? 'lucide:volume-x' : level < 50 ? 'lucide:volume-1' : 'lucide:volume-2');

    function setSounds(next: Partial<SoundPrefs>) {
        interfacePrefs.sounds = { ...interfacePrefs.sounds, ...next };
    }

</script>

<Popover bind:open align="center" width="18rem" label={t('Volume')}>
    {#snippet trigger({ open: shown })}
        <Button size="xs" compact variant={shown ? 'solid' : 'ghost'} {icon} aria_label={t('Volume')}
            tooltip={muted ? tip('Sounds are muted') : tip('Volume: {n}%', { n: level })} />
    {/snippet}
    <div class="vol win-chrome">
        <div class="vol-head">
            <div class="vol-title">{t('Volume')}</div>
            <Button size="sm" variant="ghost" icon={muted ? 'lucide:volume-x' : 'lucide:volume-2'} aria_label={muted ? t('Unmute') : t('Mute')} tooltip={muted ? tip('Sounds are muted: click to hear them again') : tip('Mute every sound')} onclick={() => setSounds({ mute: !muted })} />
        </div>
        <Slider show_value label={t('Master')} aria_label={t('Master Volume')} tooltip={tip('The volume of every sound, media players’ too')} min={VOLUME.min} max={VOLUME.max} disabled={muted} value={interfacePrefs.sounds.volume} value_text={(v) => t('{n}%', { n: v })} onchange={(v) => setSounds({ volume: v })} />
        {#if interfacePrefs.sounds.events}
            <Slider show_value label={t('Events')} tooltip={tip('The volume of notifications and what you’re told, under the master’s')} min={VOLUME.min} max={VOLUME.max} disabled={muted} value={interfacePrefs.sounds.event_volume} value_text={(v) => t('{n}%', { n: v })} onchange={(v) => setSounds({ event_volume: v })} />
        {/if}
        {#if interfacePrefs.sounds.interactions}
            <Slider show_value label={t('Interactions')} tooltip={tip('The volume of clicks and what you do, under the master’s')} min={VOLUME.min} max={VOLUME.max} disabled={muted} value={interfacePrefs.sounds.interaction_volume} value_text={(v) => t('{n}%', { n: v })} onchange={(v) => setSounds({ interaction_volume: v })} />
        {/if}
    </div>
</Popover>

<style>

    /* Portaled with the Popover, outside the window's fonts. */
    .vol {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-md);
        font-family:    var(--font-family-body);
    }

    .vol-head {
        display:         flex;
        align-items:     center;
        justify-content: space-between;
    }

    .vol-title {
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-primary);
    }

</style>
