<!-- Sequence › Render Video… (docs/editors/sequencer.md#rendering-a-video): where the video goes
     and how it's encoded, then a run of Essentials' Render Sequence with these as its inputs
     (`render-video.svelte.ts`). Its menus and defaults are the group's, from the engine; what's
     chosen is kept for the sequence. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import Modal from '#lib/components/Modal.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import PathWidget from '#lib/graph/widgets/PathWidget.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { baseName, shortPath, wholePath } from '../files/files.svelte.ts';
    import { missing, optionsOf, renderAsk, renderTarget, renderVideo, settingsFor, type RenderSettings, type RenderTarget } from './render-video.svelte.ts';
    import type { SequencerSpace } from './sequencer-space.svelte.ts';

    interface Props {
        space: SequencerSpace;
        path:  string;
    }

    let { space, path }: Props = $props();

    let got = $state<RenderTarget | null>(null);
    let loading = $state(true);
    let s = $state<RenderSettings | null>(null);
    let working = $state(false);
    /** The files folder, whole. */
    let root = '';

    $effect(() => {
        void renderTarget().then(async (x) => {
            const fresh = x && !x.missing ? settingsFor(space, path, x) : null;
            root = (await wholePath('')).replace(/(.)[\\/]+$/, '$1');
            // The sequence's folder from the files folder's, as a path picked is shown; the files
            // folder itself whole, as the File Browser shows it, rather than an empty field.
            if (fresh) fresh.folder = (await shortPath(fresh.folder)) || root;
            got = x;
            s = fresh;
            loading = false;
        });
    });

    const close = () => (renderAsk.area = null);

    /** Containers that don't suit a sequence: its source's kind, and the name's extension. */
    const UNSUITED = new Set(['source', 'file']);

    /** A menu input's options, in the language shown. */
    const options = (id: string) =>
        optionsOf(got, id).filter((o) => id !== 'container' || !UNSUITED.has(o.value)).map((o) => ({ value: o.value, label: t.node(o.label) }));

    async function render() {
        if (!s || !got || working || !s.file.trim()) return;
        working = true;
        try {
            if (await renderVideo(space, path, $state.snapshot(s), got)) close();
        } finally {
            working = false;
        }
    }

</script>

<Modal open title={t('Render “{name}”', { name: baseName(path) })} size="sm" onclose={close}>
    <form class="rd" onsubmit={(e) => { e.preventDefault(); void render(); }}>
        {#if loading}
            <div class="rd-note">{t('Reading Render Sequence…')}</div>
        {:else if !s}
            <div class="rd-note rd-error">{missing(got) || t('Render Sequence couldn’t be read: see Info')}</div>
        {:else}
            <div class="rd-heading">{t('File')}</div>
            <PathWidget compact={false} label={t('Folder')} subtype="dir_path" value={s.folder} onchange={(v) => s && (s.folder = v || root)} />
            <TextField label={t('File Name')} bind:value={s.file} error={s.file.trim() ? '' : t('Name the file')} />
            <Select label={t('Container')} options={options('container')} bind:value={s.container} />
            <Select label={t('If Exists')} options={options('if_exists')} bind:value={s.if_exists} />
            <div class="rd-heading">{t('Encoding')}</div>
            <NumberField label={t('Quality')} integer slider min={0} max={100} value={s.quality} onchange={(v) => s && (s.quality = v)} />
            <Select label={t('Encoding Speed')} options={options('speed')} bind:value={s.speed} />
            <Select label={t('Hardware')} options={options('hardware')} bind:value={s.hardware} />
            <CollapsibleSection title={t('Advanced')}>
                <div class="rd-advanced">
                    <Select label={t('Video Codec')} options={options('video_codec')} bind:value={s.video_codec} />
                    <Select label={t('Audio Codec')} options={options('audio_codec')} bind:value={s.audio_codec} />
                    <TextField label={t('Extra Arguments')} bind:value={s.extra} helper={t('More FFmpeg output options, as on its command line (-r 30)')} />
                </div>
            </CollapsibleSection>
            <div class="rd-note">{t('The sequence’s own range, at its size and frame rate.')}</div>
        {/if}
        <button type="submit" hidden aria-hidden="true"></button>
    </form>
    {#snippet footer()}
        <div class="rd-actions">
            <Button variant="outline" onclick={close}>{t('Cancel')}</Button>
            <Button icon="lucide:clapperboard" disabled={!s || working || !s.file.trim()} onclick={() => void render()}>{t('Render')}</Button>
        </div>
    {/snippet}
</Modal>

<style>

    .rd {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

    .rd-heading {
        margin-top:  var(--space-xs);
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-primary);
    }

    .rd-advanced {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

    .rd-note {
        color:     var(--colour-text-secondary);
        font-size: var(--font-size-sm);
    }

    .rd-error { color: var(--colour-feedback-error); }

    .rd-actions {
        display:         flex;
        width:           100%;
        justify-content: flex-end;
        gap:             var(--space-xs);
    }

</style>
