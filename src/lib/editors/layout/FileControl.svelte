<!-- A widget's Image Field or File Field (docs/editors/layout-editor/layout-document.md): a file
     chosen with the file dialog, or brought from this computer (its button, the design system's
     Dropzone while none is chosen, or dropped anywhere on it) into the files folder, its name
     numbered if it's taken. It holds the file's path, as a node's path
     input does, and an Image Field shows the picture. -->
<script lang="ts">

    import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import CompactLabel from '#lib/components/CompactLabel.svelte';
    import Dropzone from '#lib/components/Dropzone.svelte';
    import { report } from '#lib/app/engine.svelte.ts';
    import { message } from '#lib/app/errors.ts';
    import { chooseFile, choosePicture, PICTURE_EXTENSIONS } from '#lib/editors/files/file-dialog.svelte.ts';
    import { baseName, shortPath, upload } from '#lib/editors/files/files.svelte.ts';
    import { pictureUrl } from './values.ts';

    interface Props {
        label:    string;
        /** The path held, empty for none. */
        value:    string;
        picture:  boolean;
        /** Where a file from this computer goes, in the files folder. */
        folder:   string;
        /** The Dropzone while nothing is chosen. */
        drop:     boolean;
        onchange: (path: string) => void;
    }

    let { label, value, picture, folder, drop, onchange }: Props = $props();

    let input = $state<HTMLInputElement>();
    let busy = $state(false);
    let over = $state(false);

    const remote = $derived(/^https?:\/\//i.test(value.trim()));

    function choose() {
        const request = {
            title: t('Choose {name}', { name: label }),
            action: t('Accept'),
            action_icon: 'lucide:check',
            onpick: async (path: string) => onchange(await shortPath(path))
        };
        if (picture) choosePicture(request);
        else chooseFile({ ...request, mode: 'open' });
    }

    async function bring(file: File | undefined) {
        if (!file || busy) return;
        if (picture && !PICTURE_EXTENSIONS.some((x) => file.name.toLowerCase().endsWith(x))) {
            report('warning', rpt('{name}: that isn’t a picture JIG shows ({extensions}).', { name: label, extensions: PICTURE_EXTENSIONS.join(', ') }));
            return;
        }
        busy = true;
        try {
            onchange(await shortPath(await upload(folder.trim() || 'Uploads', file, false, true)));
        } catch (e) {
            report('error', rpt('Couldn’t bring in {name}: {error}', { name: file.name, error: message(e) }));
        } finally {
            busy = false;
        }
    }

    // The Dropzone takes what's dropped on it itself.
    function dropped(e: DragEvent) {
        over = false;
        const file = e.dataTransfer?.files[0];
        if (!file || e.defaultPrevented) return;
        e.preventDefault();
        void bring(file);
    }

    const dragging = (e: DragEvent) => {
        if (!e.dataTransfer?.types.includes('Files') || e.defaultPrevented) return;
        e.preventDefault();
        over = true;
    };

</script>

<div class="fc" class:is-over={over} role="group" aria-label={label} ondragover={dragging} ondragleave={() => (over = false)} ondrop={dropped}>
    <div class="fc-row">
        <CompactLabel text={label} />
        <span class="fc-name" data-tooltip={value || undefined}>
            {#if value}{baseName(value)}{:else}<span class="fc-none">{t('None')}</span>{/if}
        </span>
        <Button size="xs" compact variant="ghost" icon="lucide:folder-open" aria_label={t('Choose {name}', { name: label })} tooltip={tip('Choose one in the file dialog')} onclick={choose} />
        <Button size="xs" compact variant="ghost" icon="lucide:upload" loading={busy} aria_label={t('Bring {name} from this computer', { name: label })} tooltip={tip('Bring one from this computer into {folder}, or drop it here', { folder: folder.trim() || 'Uploads' })} onclick={() => input?.click()} />
        {#if value}
            <Button size="xs" compact variant="ghost" icon="lucide:x" aria_label={t('Clear {name}', { name: label })} tooltip={tip('Clear')} onclick={() => onchange('')} />
        {/if}
    </div>
    {#if picture && value && !remote}
        <img class="fc-picture" src={pictureUrl(value)} alt="" />
    {:else if drop && !value}
        <div class="fc-drop">
            <Dropzone
                accept={picture ? PICTURE_EXTENSIONS.join(',') : '*/*'}
                title={picture ? t('Drop a picture here, or click to choose one') : t('Drop a file here, or click to choose one')}
                description={tip('From this computer, into {folder}', { folder: folder.trim() || 'Uploads' })}
                loading={busy}
                onfile={(f) => void bring(f)}
            />
        </div>
    {/if}
    <input bind:this={input} class="fc-input" type="file" accept={picture ? PICTURE_EXTENSIONS.join(',') : undefined} tabindex="-1" onchange={(e) => { const el = e.currentTarget; void bring(el.files?.[0]); el.value = ''; }} />
</div>

<style>

    .fc {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
        min-width:      0;
        border-radius:  var(--radius-sm);
    }

    .fc.is-over { outline: var(--border-width-md) dashed var(--colour-accent); outline-offset: 2px; }

    .fc-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
        height:      var(--control-compact-height);
        font-size:   var(--control-compact-font-size);
        min-width:   0;
    }

    .fc-name {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

    .fc-none { color: var(--colour-text-tertiary); }

    .fc-picture {
        display:       block;
        max-width:     100%;
        max-height:    10rem;
        object-fit:    contain;
        border-radius: var(--radius-sm);
    }

    .fc-drop { font-size: var(--font-size-xs); }

    .fc-input { display: none; }

</style>
