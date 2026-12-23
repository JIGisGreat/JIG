<!-- Preferences › Interface › Sounds (docs/editors/preferences/interface.md#sounds): the pack, with
     Play to hear it, the master volume and Mute, which the tray has too, then Events and
     Interactions, each a switch for them all, its own volume while it's on (the tray's too) and a
     switch for each with a button to hear its sound. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import Select from '#lib/components/Select.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import { interfacePrefs } from '#lib/app/interface.svelte.ts';
    import { isPack, PACKS } from '#lib/app/sounds/library.ts';
    import { playSound } from '#lib/app/sounds/player.ts';
    import { EVENT_SOUNDS, INTERACTION_SOUNDS, INTERACTIONS, PREVIEW_SOUND, SOUND_EVENTS, VOLUME, type Interaction, type SoundEvent, type SoundPrefs } from '#lib/app/sounds/prefs.ts';
    import { eventLabel, interactionLabel, packWords } from '#lib/app/sounds/words.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import PrefFields from './PrefFields.svelte';
    import PrefSub from './PrefSub.svelte';

    const prefs = $derived(interfacePrefs.sounds);
    const packs = $derived(PACKS.map((p) => ({ value: p, ...packWords(p) })));

    function set(next: Partial<SoundPrefs>) {
        interfacePrefs.sounds = { ...interfacePrefs.sounds, ...next };
    }

    function switchEvent(e: SoundEvent, on: boolean) {
        const off = interfacePrefs.sounds.off.filter((x) => x !== e);
        set({ off: on ? off : [...off, e] });
    }

    function switchInteraction(k: Interaction, on: boolean) {
        const off = interfacePrefs.sounds.interactions_off.filter((x) => x !== k);
        set({ interactions_off: on ? off : [...off, k] });
    }

</script>

<PrefFields>
    <div class="snd-row">
        <div class="snd-grow">
            <Select label={t('Pack')} options={packs} value={prefs.pack} onchange={(o) => { if (o && isPack(o.value)) set({ pack: o.value }); }} />
        </div>
        <Button icon="lucide:play" disabled={prefs.mute} tooltip={prefs.mute ? tip('Sounds are muted') : tip('Hear the pack')} onclick={() => playSound(PREVIEW_SOUND)}>{t('Play')}</Button>
    </div>
    <NumberField label={t('Master Volume (%)')} integer slider min={VOLUME.min} max={VOLUME.max} value={prefs.volume} onchange={(v) => set({ volume: Math.round(v) })} />
    <Switch label={t('Mute')} checked={prefs.mute} onchange={(v) => set({ mute: v })} />
    <FieldHint>{t('The master volume and Mute are every sound’s, media players’ too: at a master of 50%, a player at 100% plays at 50%. Do Not Disturb silences the events. All are in the tray’s pop-up too.')}</FieldHint>
</PrefFields>

<PrefSub title={t('Events')} description={tip('A sound when something happens that you may want to know about, whichever window or workspace is in front: on by default, each turned off on its own. Runs you start by Ctrl+Shift+click make none, nor do dashboards’ and widgets’ data.')}>
    <PrefFields>
        <Switch label={t('Sounds for Events')} checked={prefs.events} onchange={(v) => set({ events: v })} />
        {#if prefs.events}
            <NumberField label={t('Event Volume (%)')} integer slider min={VOLUME.min} max={VOLUME.max} value={prefs.event_volume} onchange={(v) => set({ event_volume: Math.round(v) })} />
        {/if}
        {#each SOUND_EVENTS as e (e)}
            <div class="snd-row">
                <div class="snd-grow">
                    <Switch label={eventLabel(e)} disabled={!prefs.events} checked={!prefs.off.includes(e)} onchange={(v) => switchEvent(e, v)} />
                </div>
                {#if EVENT_SOUNDS[e]}
                    {@const sound = EVENT_SOUNDS[e]}
                    <Button size="sm" variant="ghost" icon="lucide:volume-2" disabled={prefs.mute} aria_label={t('Play {sound}', { sound: eventLabel(e) })} tooltip={tip('Hear its sound')} onclick={() => playSound(sound)} />
                {/if}
            </div>
        {/each}
    </PrefFields>
</PrefSub>

<PrefSub title={t('Interactions')} description={tip('A sound for what you do: off by default, each turned off on its own. Do Not Disturb leaves them be; Mute silences them.')}>
    <PrefFields>
        <Switch label={t('Sounds for Interactions')} checked={prefs.interactions} onchange={(v) => set({ interactions: v })} />
        {#if prefs.interactions}
            <NumberField label={t('Interaction Volume (%)')} integer slider min={VOLUME.min} max={VOLUME.max} value={prefs.interaction_volume} onchange={(v) => set({ interaction_volume: Math.round(v) })} />
        {/if}
        {#each INTERACTIONS as k (k)}
            <div class="snd-row">
                <div class="snd-grow">
                    <Switch label={interactionLabel(k)} disabled={!prefs.interactions} checked={!prefs.interactions_off.includes(k)} onchange={(v) => switchInteraction(k, v)} />
                </div>
                <Button size="sm" variant="ghost" icon="lucide:volume-2" disabled={prefs.mute} aria_label={t('Play {sound}', { sound: interactionLabel(k) })} tooltip={tip('Hear its sound')} onclick={() => playSound(INTERACTION_SOUNDS[k][0], 'interactions')} />
            </div>
        {/each}
    </PrefFields>
</PrefSub>

<style>

    .snd-row {
        display:     flex;
        align-items: flex-end;
        gap:         var(--space-xs);
    }

    .snd-grow {
        flex:      1;
        min-width: 0;
    }

</style>
