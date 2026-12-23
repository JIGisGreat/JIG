<!-- A text input that holds a path (docs/graph/nodes/input-widgets.md#paths), as Blender's file
     path fields: the text, and a button that picks one in the file dialog. A file whose node has a
     Folder beside it fills both, the folder there and the name here. Picks inside the files folder
     are kept relative to it. A picture's offers the image resources too, and a picked one is its
     reference, `image:<id>`, shown by its name until something is typed there. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { chooseFile, choosePicture, IMAGE_EXTENSIONS, PICTURE_EXTENSIONS } from '#lib/editors/files/file-dialog.svelte.ts';
    import { baseName, isWhole, join, parent, shortPath } from '#lib/editors/files/files.svelte.ts';
    import { imageResources, loadImages } from '#lib/editors/assets/images.svelte.ts';

    interface Props {
        value:    string;
        label:    string;
        subtype:  'file_path' | 'dir_path';
        onchange: (value: string) => void;
        /** A hint shown in the empty field. */
        placeholder?: string;
        /** The Folder input a picked file's folder goes into, when it isn't linked. */
        folder?:  { value: string; onchange: (value: string) => void };
        /** A picture: one a place shows, or any JIG reads. */
        picture?: 'shown' | 'any';
        compact?: boolean;
    }

    let { value, label, subtype, onchange, folder, picture, placeholder, compact = true }: Props = $props();

    const IMAGE = 'image:';

    /** The image resource it names, shown by its name: renaming or filing it keeps it. */
    const kept = $derived(picture && value.startsWith(IMAGE) ? imageResources.list.find((i) => i.key === value) : undefined);
    $effect(() => { if (picture && value.startsWith(IMAGE) && !imageResources.loaded) void loadImages(); });

    const text = (e: Event) => onchange((e.currentTarget as HTMLInputElement).value);

    function pick() {
        const dir = subtype === 'dir_path';
        // Where the value is now: the folder, or the file's folder (in the Folder beside it).
        const file = value.startsWith(IMAGE) ? '' : value;
        const there = folder?.value && file && !isWhole(file) ? join(folder.value, file) : file || folder?.value || '';
        const request = {
            title: t('Choose {input}', { input: label }),
            action: t('Accept'),
            action_icon: 'lucide:check',
            folders: !dir && !folder,
            start: (dir ? there : parent(there)) || undefined,
            name: dir || !file ? undefined : baseName(file),
            onpick: async (path: string) => {
                if (path.startsWith(IMAGE)) return onchange(path);
                const short = await shortPath(path);
                if (dir || !folder) return onchange(short);
                folder.onchange((await shortPath(parent(path) ?? '')) || '');
                onchange(baseName(path));
            }
        };
        if (picture && !dir) {
            choosePicture({ ...request, extensions: picture === 'any' ? IMAGE_EXTENSIONS : PICTURE_EXTENSIONS });
        } else {
            chooseFile({ ...request, mode: dir ? 'folder' : 'open' });
        }
    }

    const choose_tip = $derived(
        subtype === 'dir_path' ? tip('Choose a folder in the file dialog')
        : picture ? tip('Choose a picture from the files or the image resources')
        : tip('Choose a file in the file dialog')
    );

</script>

<div class="pw">
    <!-- One field either way, so typing over a resource's name, which replaces its reference
         with what's typed, keeps the caret. -->
    <div class="pw-field" data-tooltip={kept ? tip('The image resource “{name}”', { name: kept.name }) : undefined}>
        <TextField {compact} {label} value={kept?.name ?? value} {placeholder} oninput={text} />
    </div>
    <!-- Beside a form's field (not compact), as tall as it. -->
    <Button
        size={compact ? 'xs' : 'md'}
        {compact}
        variant="ghost"
        icon="lucide:folder-open"
        aria_label={t('Choose {input}', { input: label })}
        tooltip={choose_tip}
        onclick={pick}
    />
</div>

<style>

    .pw {
        display:     flex;
        align-items: flex-end;
        gap:         var(--space-3xs);
        min-width:   0;
    }

    .pw-field {
        flex:      1;
        min-width: 0;
    }


</style>
