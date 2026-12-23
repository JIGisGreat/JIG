<!-- What goes with the message being written: pictures
     (docs/ai/models/replies-and-embeddings.md#images-in-messages), kept in the engine's cache as
     they're added, and other files (docs/editors/chat/composer.md#files), one from this computer
     written into the files folder first. Pasted, dropped or attached in the composer, which passes
     those on here; shown above the message, each with a button to take it out. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { choosePicture } from '#lib/editors/files/file-dialog.svelte.ts';
    import { baseName } from '#lib/editors/files/files.svelte.ts';
    import { imageUrl } from '#lib/graph/images.svelte.ts';
    import { chatSpace } from './chats.svelte.ts';
    import { attachedIcon, isPicturePath, loadPicture, picturesIn, uploadAttachment, uploadPicture } from './pictures.ts';

    interface Props {
        area:    AreaLeaf;
        /** How many are still being kept: the message waits for them. */
        adding?: number;
    }

    let { area, adding = $bindable(0) }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = chatSpace(area);
    const pictures = $derived(space.pictures ?? []);
    const files = $derived(space.files ?? []);

    /** Wait for each to be kept, then add it to the area's pictures or files. */
    async function add(kind: 'pictures' | 'files', kept: Promise<string | null>[]) {
        adding += kept.length;
        for (const got of kept) {
            const it = await got;
            adding--;
            const now = space[kind] ?? [];
            if (it && !now.includes(it)) space[kind] = [...now, it];
        }
    }

    /** Files from this computer: pictures as pictures, the rest attached. */
    function take(given: Iterable<File> | null | undefined) {
        const all = [...(given ?? [])];
        const shown = picturesIn(all);
        if (shown.length) void add('pictures', shown.map(uploadPicture));
        const others = all.filter((f) => !shown.includes(f));
        if (others.length) void add('files', others.map(uploadAttachment));
    }

    /** Files pasted into the composer; text is pasted as it would be. */
    export function pasted(e: ClipboardEvent) {
        if (!e.clipboardData?.files.length) return;
        e.preventDefault();
        take(e.clipboardData.files);
    }

    export const carriesFiles = (e: DragEvent) => !!e.dataTransfer?.types.includes('Files');

    export function dropped(e: DragEvent) {
        if (!carriesFiles(e)) return;
        e.preventDefault();
        e.stopPropagation(); // the window's drop would import a prompt's Markdown or a package
        take(e.dataTransfer?.files);
    }

    /** A file the engine has, or an image kept as a resource, picked in the file dialog. */
    export function attach() {
        choosePicture({
            title: t('Attach'),
            action: t('Attach'),
            action_icon: 'lucide:paperclip',
            extensions: undefined,
            onpick: (path) => {
                if (isPicturePath(path)) void add('pictures', [loadPicture(path)]);
                else if (!files.includes(path)) space.files = [...files, path];
            }
        });
    }

</script>

{#if pictures.length || files.length || adding}
    <div class="cp">
        {#each pictures as ref (ref)}
            <div class="cp-item">
                <div class="cp-frame"><img src={imageUrl(ref)} alt={t('Attached')} loading="lazy" decoding="async" /></div>
                <div class="cp-remove">
                    <Button size="xs" compact variant="solid" round icon="lucide:x" tooltip={tip('Remove the picture')}
                        onclick={() => { space.pictures = pictures.filter((p) => p !== ref); }} />
                </div>
            </div>
        {/each}
        {#each files as path (path)}
            <div class="cp-file" data-tooltip={path}>
                <Icon icon={attachedIcon(path)} size="1rem" colour="currentColor" />
                <div class="cp-name" translate="no">{baseName(path)}</div>
                <Button size="xs" compact variant="ghost" round icon="lucide:x" tooltip={tip('Remove the file')}
                    onclick={() => { space.files = files.filter((p) => p !== path); }} />
            </div>
        {/each}
        {#each { length: adding } as _, i (i)}
            <div class="cp-item" role="img" aria-label={t('Adding an attachment')}><Icon icon="lucide:loader" size="1rem" colour="currentColor" /></div>
        {/each}
    </div>
{/if}

<style>

    .cp {
        display:     flex;
        flex-wrap:   wrap;
        align-items: center;
        gap:         var(--space-xs);
        padding:     var(--space-2xs);
    }

    .cp-item {
        position:        relative;
        display:         flex;
        align-items:     center;
        justify-content: center;
        width:           4rem;
        height:          4rem;
        border:          var(--border-width-sm) solid var(--colour-border-default);
        border-radius:   var(--radius-md);
        background:      var(--colour-bg-subtle);
        color:           var(--colour-text-secondary);
    }

    /* Square, inside a frame that clips it: the remove button sits outside the frame. */
    .cp-frame {
        width:         100%;
        height:        100%;
        overflow:      hidden;
        border-radius: inherit;
    }

    .cp-frame img {
        display:       block;
        width:         100%;
        height:        100%;
        border-radius: 0;
        object-fit:    cover;
    }

    .cp-remove {
        position: absolute;
        top:      calc(-1 * var(--space-2xs));
        inset-inline-end:    calc(-1 * var(--space-2xs));
    }

    /* A file: its icon, its name and the button that takes it out, in a pill. */
    .cp-file {
        display:        inline-flex;
        align-items:    center;
        gap:            var(--space-2xs);
        max-width:      16rem;
        padding-block:  var(--space-3xs);
        padding-inline: var(--space-xs) var(--space-3xs);
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-pill);
        background:     var(--colour-bg-subtle);
        color:          var(--colour-text-secondary);
    }

    .cp-name {
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
        color:         var(--colour-text-primary);
        font-size:     var(--font-size-xs);
    }

</style>
