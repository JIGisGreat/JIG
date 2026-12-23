<!-- The Task editor's Notes: the task's notes as Markdown, edited in place (double-click, or Edit),
     saved when the field loses focus or on Ctrl+Enter; Esc puts them back. Insert Picture writes a
     reference to a picture picked in the picture dialog at the caret: its path, or `image:<id>`. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    import { tick } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import Markdown from '#lib/components/Markdown.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import DictateButton from '#lib/app/DictateButton.svelte';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { enginePicture } from '#lib/app/picture-urls.ts';
    import { imageResources } from '#lib/editors/assets/images.svelte.ts';
    import { choosePicture } from '#lib/editors/files/file-dialog.svelte.ts';
    import { setSection, taskSpace, updateTask, type Task } from './tasks.svelte.ts';

    interface Props {
        area: AreaLeaf;
        task: Task;
    }

    let { area, task: tk }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = taskSpace(area);

    let editing = $state(false);
    let draft = $state('');
    let notes_box: HTMLDivElement | undefined = $state();
    let cancelled = false;
    /** The picture dialog is open: the field losing focus to it isn't the end of editing. */
    let picking = false;
    /** Where the caret was when the field last lost focus, for this task. */
    let caret: { task: string; start: number; end: number } | null = null;

    const field = () => notes_box?.querySelector('textarea') ?? undefined;

    /** Edit the notes: the section opens and the field takes the keys, the caret at `at`; `kept`
        when the draft already holds what's to be edited. */
    export async function edit(at?: number, kept = false) {
        if (!editing && !kept) draft = tk.notes;
        editing = true;
        setSection(space, 'notes', true);
        await tick();
        const box = field();
        box?.focus();
        if (box && at !== undefined) box.setSelectionRange(at, at);
    }

    /** Insert a picture at the caret, from the picture dialog: its path, or `image:<id>` for
        one kept as a resource, so it follows the file or the resource rather than being copied. */
    export function insertPicture() {
        const box = field();
        const at = editing && box ? { start: box.selectionStart, end: box.selectionEnd }
            : caret?.task === tk.id ? caret : { start: tk.notes.length, end: tk.notes.length };
        const id = tk.id;
        if (!editing) draft = tk.notes;
        picking = true;
        choosePicture({
            title: t('Insert Picture'),
            action: t('Insert'),
            action_icon: 'lucide:image-plus',
            onpick: (path) => {
                picking = false;
                if (tk.id !== id) return;
                const text = `![${pictureName(path)}](${path.includes(' ') || path.includes(')') ? `<${path}>` : path})`;
                draft = draft.slice(0, at.start) + text + draft.slice(at.end);
                void edit(at.start + text.length, true);
            },
            oncancel: () => {
                picking = false;
                if (editing) void edit(at.end);
            }
        });
    }

    /** What a picture is called in its reference: a resource's name, or a file's without its
        extension. */
    function pictureName(path: string): string {
        const kept = imageResources.list.find((i) => i.key === path)?.name;
        const name = kept ?? path.split(/[\\/]/).pop()!.replace(/\.[^.]+$/, '');
        return name.replace(/[[\]]/g, '');
    }

    function finish(e: FocusEvent) {
        const box = e.currentTarget as HTMLTextAreaElement;
        caret = { task: tk.id, start: box.selectionStart, end: box.selectionEnd };
        if (picking) return;
        editing = false;
        if (!cancelled && draft !== tk.notes) void updateTask(tk.id, { notes: draft }, t('Change Notes'));
        cancelled = false;
    }

    function notes_keys(e: KeyboardEvent) {
        e.stopPropagation();
        const box = e.currentTarget as HTMLTextAreaElement;
        if (e.key === 'Escape') {
            cancelled = true;
            box.blur();
        } else if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) box.blur();
    }

    const toggle = (open: boolean) => {
        setSection(space, 'notes', open);
    };

</script>

<CollapsibleSection title={t('Notes')} open={!space.closed.includes('notes')} ontoggle={toggle}>
    {#snippet actions()}
        {#if editing}
            <!-- Pressed without taking focus, so the field stays open with its caret. -->
            <!-- svelte-ignore a11y_no_static_element_interactions -->
            <div class="tk-keep-focus" onmousedown={(e) => e.preventDefault()}>
                <Button size="xs" compact variant="ghost" icon="lucide:image-plus" tooltip={tip('Insert a picture at the caret, from the files or the resources')}
                    onclick={insertPicture}>{t('Insert Picture…')}</Button>
            </div>
            <DictateButton field={() => notes_box?.querySelector('textarea')} />
        {:else}
            <Button size="xs" compact variant="ghost" icon="lucide:pencil" onclick={() => void edit()}>{t('Edit')}</Button>
        {/if}
    {/snippet}
    {#if editing}
        <div class="tk-notes-edit" bind:this={notes_box}>
            <TextArea aria_label={t('Notes')} placeholder={t('Markdown: **bold**, lists, links, [ ] check boxes')} bind:value={draft} height="10rem" max_height="40rem" onblur={finish} onkeydown={notes_keys} />
            <div class="tk-hint">{t('Saved when you click away, or Ctrl+Enter; Esc puts it back.')}</div>
        </div>
    {:else if tk.notes.trim()}
        <!-- svelte-ignore a11y_no_static_element_interactions -->
        <div class="tk-notes" ondblclick={() => void edit()}><Markdown source={tk.notes} resolve={enginePicture} /></div>
    {:else}
        <button type="button" class="tk-empty-notes" onclick={() => void edit()}>{t('No notes yet. Click to write some, in Markdown.')}</button>
    {/if}
</CollapsibleSection>

<style>

    .tk-notes { color: var(--colour-text-primary); }

    .tk-notes-edit {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .tk-empty-notes {
        all:           unset;
        padding:       var(--space-xs);
        border-radius: var(--radius-sm);
        color:         var(--colour-text-tertiary);
        cursor:        text;
    }

    .tk-empty-notes:hover { background: var(--colour-state-hover); }
    .tk-empty-notes:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .tk-keep-focus { display: contents; }

    .tk-hint { color: var(--colour-text-tertiary); }

</style>
