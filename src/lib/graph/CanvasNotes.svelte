<!-- What's over the canvas's top left: the path into groups with Exit Group, and why the canvas
     can't be changed, a locked workflow (docs/graph/model.md#locked-workflows) or a linked group
     (docs/graph/groups.md#linked-workflows), with Unlock, Open and Make Local. Inside SvelteFlow. -->
<script lang="ts">

    import { assetLibraries, libraryNamed } from '#lib/editors/assets/asset-libraries.svelte.ts';
    import { Panel } from '@xyflow/svelte';
    import Breadcrumb from '#lib/components/Breadcrumb.svelte';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { pushBack } from '#lib/app/open-editor.svelte.ts';
    import { findPrompt } from '#lib/editors/assets/library.svelte.ts';
    import { showPrompt } from '#lib/editors/agents/show.ts';
    import { useEditor, useWorkflow } from './context.ts';
    import { isLinkKey, PROMPT_PREFIX } from './editor.svelte.ts';
    import { exitGroup, exitTo, makeLocal } from './grouping.ts';
    import { askUnlock, openWorkflow, workflowName } from './workflow.svelte.ts';
    import { nodeSpace } from './NodeEditor.svelte';
    import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    const wf = useWorkflow();
    // A wall display's node editor only shows the graph
    // (docs/editors/dashboard/wall-display.md#editors-on-a-wall).
    const wall = onWall();
    const editor = useEditor();

    const full_path = $derived(
        editor.path.slice(1).map((entry, i) => ({
            label: editor.groups[entry.group]?.name ?? '',
            onclick: () => exitTo(editor, i + 2)
        }))
    );
    // A deep path keeps its first group and its last two, with … for the rest (a click goes to the
    // group before the last two), so it never covers the canvas (QA-70).
    const KEEP_TAIL = 2;
    const group_path = $derived(
        full_path.length > KEEP_TAIL + 2
            ? [full_path[0], { label: '…', onclick: full_path[full_path.length - KEEP_TAIL - 1].onclick }, ...full_path.slice(-KEEP_TAIL)]
            : full_path
    );

    /** The outermost linked group on the path: what Make Local copies. */
    const linked_at = $derived(editor.path.findIndex((p) => isLinkKey(p.group)));
    const linked_from = $derived.by(() => {
        if (linked_at < 0) return null;
        const link = editor.groups[editor.path[linked_at].group]?.link;
        if (!link) return null;
        if (link.library) {
            const key = editor.path[linked_at].group;
            const name = assetLibraries.items.find((i) => i.key === key)?.name ?? (link.prompt || link.workflow || '');
            return { id: '', key: '', prompt: undefined, name, is_prompt: false, library: libraryNamed(link.library)?.name ?? link.library };
        }
        if (link.prompt) {
            const prompt = findPrompt(PROMPT_PREFIX + link.prompt);
            return { id: '', key: PROMPT_PREFIX + link.prompt, prompt: prompt?.path, name: prompt?.name ?? link.prompt, is_prompt: true };
        }
        return { id: link.workflow ?? '', key: '', prompt: undefined, name: (link.workflow && workflowName(link.workflow)) || t('another workflow'), is_prompt: false };
    });

    /** Copy the linked group into this workflow, and stay inside the copy. */
    function make_local() {
        const at = linked_at;
        const { instance } = editor.path[at];
        const parent = editor.doc.editorFor(editor.path[at - 1].group);
        const gid = instance && makeLocal(parent, instance);
        if (!gid) return;
        editor.doc.liveGroup(gid);
        editor.path = editor.path.map((p, i) => (i === at ? { ...p, group: gid } : p));
    }

    /** Show the workflow the linked group comes from, in this area, with Back to return here; a
        prompt in the Prompts editor (docs/editors/window/editor-types.md#opening-editors). */
    async function open_source() {
        if (linked_from?.key) return showPrompt(linked_from.key);
        const id = linked_from?.id;
        const opened = id && (await openWorkflow(id));
        if (!opened) return;
        pushBack(area, wf.name);
        nodeSpace(area).workflow = opened.id;
    }

</script>

{#if group_path.length || editor.doc.locked || wall}
    <Panel position="top-left">
        {#if group_path.length}
            <div class="cn-path">
                <Breadcrumb leading aria_label={t('Group path')} items={group_path} />
                <Button size="xs" variant="ghost" icon="lucide:log-out" tooltip={tip('Leave the group ({key})', { key: t('Tab', null, 'key') })} onclick={() => exitGroup(editor)}>
                    {t('Exit group')}
                </Button>
            </div>
        {/if}
        {#if wall}
            <div class="cn-note" role="note">
                <Icon icon="lucide:eye" size="1em" colour="currentColor" />
                <div class="cn-text">{t('On a wall display: view only')}</div>
            </div>
        {:else if editor.doc.locked}
            <div class="cn-note cn-note--locked" role="note">
                <Icon icon="lucide:lock" size="1em" colour="currentColor" />
                <div class="cn-text">{t('Locked: read-only')}</div>
                <Button size="xs" variant="ghost" icon="lucide:lock-open" tooltip={tip('Unlock it so it can be changed')} onclick={() => askUnlock(wf.id, wf.name)}>{t('Unlock')}</Button>
            </div>
        {/if}
        {#if linked_from}
            <div class="cn-note" role="note">
                <Icon icon="lucide:link" size="1em" colour="currentColor" />
                <div class="cn-text">{'library' in linked_from ? t('Linked from “{name}” in the library “{library}”: read-only', { name: linked_from.name, library: linked_from.library }) : linked_from.is_prompt ? t('Linked from the prompt “{name}”: read-only', { name: linked_from.name }) : t('Linked from “{name}”: read-only', { name: linked_from.name })}</div>
                {#if !('library' in linked_from)}<Button size="xs" variant="ghost" icon="lucide:external-link" tooltip={linked_from.key ? tip('Open “{name}” in the Prompts editor', { name: linked_from.name }) : tip('Show “{name}” in this editor to edit it', { name: linked_from.name })} onclick={open_source}>{t('Open')}</Button>{/if}
                {#if !wall && !editor.doc.missing[editor.path[linked_at].group]}
                    <Button size="xs" variant="ghost" icon="lucide:copy" tooltip={tip('Make a local copy that can be edited here')} onclick={make_local}>{t('Make Local')}</Button>
                {/if}
            </div>
        {/if}
    </Panel>
{/if}

<style>

    .cn-path {
        max-width:     min(32rem, 70%);
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        padding:       var(--space-3xs) var(--space-xs);
        background:    color-mix(in srgb, var(--colour-bg-surface) 85%, transparent);
        border-radius: var(--radius-md);
        font-size:     var(--font-size-xs);
    }

    .cn-note {
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        margin-top:    var(--space-2xs);
        padding:       var(--space-3xs) var(--space-xs);
        background:    color-mix(in srgb, var(--colour-feedback-info) 18%, var(--colour-bg-surface));
        border-radius: var(--radius-md);
        font-size:     var(--font-size-xs);
        color:         var(--colour-text-primary);
    }

    .cn-text { white-space: nowrap; }

    .cn-note--locked { background: color-mix(in srgb, var(--colour-feedback-warning) 18%, var(--colour-bg-surface)); }

</style>
