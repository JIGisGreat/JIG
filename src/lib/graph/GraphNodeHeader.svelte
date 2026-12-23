<!-- A node's header (GraphNode.svelte): collapse, icon and title (renamed in place with F2), a
     group's link, user count and Edit Group, the run's time and cache mark, Run to Here, and a
     pulsing mark while its run waits for the user's answer (an Agent's tool call, or a group with one
     inside), which opens the window's Notifications
     (docs/editors/window/status-bar.md#system-notifications). A collapsed node's sockets are its
     children. -->
<script lang="ts">

    import type { Snippet } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { useEditor, useWorkflow } from './context.ts';
    import { enterGroup, makeLocal, makeUnique } from './grouping.ts';
    import { headerIconColour, nodeIcon } from './icons.ts';
    import type { DocGroup, GraphNodeData, NodeDescriptor } from './types.ts';
    import type { NodeRunState } from './run.svelte.ts';
    import { linkedFrom } from '#lib/editors/assets/library.svelte.ts';
    import { approvals } from '#lib/editors/chat/chats.svelte.ts';
    import { openNotifications } from '#lib/app/notifications.svelte.ts';
    import { engine } from '#lib/app/engine.svelte.ts';
    import { lookKey } from '#lib/components/chart-look.svelte.ts';
    import { milliseconds } from '#lib/app/when.ts';
    import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        id:         string;
        data:       GraphNodeData;
        def:        NodeDescriptor | undefined;
        /** Its group's definition, when it's a group instance. */
        group_def:  DocGroup | undefined;
        /** Its header's colour, as CSS. */
        header:     string;
        /** Its linked group's source is missing. */
        missing:    boolean;
        broken:     boolean;
        collapsed:  boolean;
        node_state: NodeRunState | undefined;
        /** Its engine path, in the instance context the area entered through. */
        path:       string;
        children:   Snippet;
    }

    let { id, data, def, group_def, header, missing, broken, collapsed, node_state, path, children }: Props = $props();

    const wf = useWorkflow();
    const editor = useEditor();

    const users = $derived(group_def && data.group ? editor.userCount(data.group) : 0);
    // Linked from another workflow (docs/graph/groups.md#linked-workflows).
    const link = $derived(group_def?.link);
    const link_title = $derived.by(() => {
        if (!link || !data.group) return '';
        if (missing) return tip('Linked, but {problem}.', { problem: editor.doc.missingWhy(data.group) ?? '' });
        const from = linkedFrom(link);
        return editor.readonly ? tip('Linked from {source}.', { source: from }) : tip('Linked from {source}. Click to make a local copy that can be edited here.', { source: from });
    });
    const title = $derived(editor.nodeTitle(data));
    const icon = $derived(nodeIcon(def, group_def));
    // A group's icon in its own colour, unless that wouldn't read on the header (WCAG's 3:1 for
    // what isn't text): then the header's text, as an icon with none (E45). Only for a group with
    // a colour, again when the header's colour or the theme changes.
    let header_el: HTMLDivElement | undefined = $state();
    const icon_colour = $derived.by(() => {
        const own = group_def?.icon_colour;
        if (!own || !header_el) return 'currentColor';
        return headerIconColour(own, header, lookKey(), header_el);
    });
    /** Nodes that run can be run up to (Run to Here,
     * docs/graph/execution/running.md#run-to-here). */
    const runnable = $derived(!broken && (def?.kind === 'node' || def?.kind === 'group') && !onWall());

    // Questions from this node, or from inside it when it's a group, in any run of this workflow
    // (the one shown, one started before a reload, an automation's).
    const asking = $derived(approvals.list.filter((a) =>
        (a.node === path || a.node.startsWith(`${path}/`)) &&
        (a.run === wf.run.id || engine.queue.some((r) => r.id === a.run && r.workflow.id === wf.id))
    ).length);

    function run_to_here() {
        void wf.run.start({ viewer: path, cache: editor.cacheMode() });
    }

    // Renaming in the header (F2, or the node's context menu): sets the node's label.
    const renaming = $derived(editor.renaming === id);
    function finish_rename(input: HTMLInputElement, keep: boolean) {
        if (editor.renaming !== id) return;
        editor.renaming = null;
        if (!keep) return;
        const label = input.value.trim();
        editor.setUI(id, 'label', label && label !== editor.nodeTitle({ ...data, ui: { ...data.ui, label: undefined } }) ? label : undefined);
    }
    function focus_select(el: HTMLElement) {
        const input = el.querySelector('input');
        requestAnimationFrame(() => { input?.focus(); input?.select(); });
    }

    const stop = (fn: () => void) => (e: MouseEvent) => { e.stopPropagation(); fn(); };

</script>

<div class="gn-header" style="--gn-header: {header}" bind:this={header_el}>
    <div class="gn-hbtn nodrag">
        <Button
            variant="ghost"
            size="xs"
            icon={collapsed ? 'lucide:chevron-right' : 'lucide:chevron-down'}
            aria_label={collapsed ? t('Expand node') : t('Collapse node')}
            disabled={editor.readonly}
            onclick={() => editor.setUI(id, 'collapsed', !collapsed)}
        />
    </div>
    <div class="gn-icon" aria-hidden="true"><Icon {icon} size="0.95em" colour={icon_colour} /></div>
    {#if renaming}
        <div class="gn-rename nodrag" use:focus_select>
            <TextField
                compact
                aria_label={t('Node label')}
                value={title}
                onblur={(e) => finish_rename(e.currentTarget as HTMLInputElement, true)}
                onkeydown={(e) => {
                    e.stopPropagation();
                    if (e.key === 'Enter') finish_rename(e.currentTarget as HTMLInputElement, true);
                    if (e.key === 'Escape') finish_rename(e.currentTarget as HTMLInputElement, false);
                }}
            />
        </div>
    {:else}
        <span class="gn-title" ondblclick={() => { if (!editor.readonly) editor.renaming = id; }} role="presentation">{title}</span>
    {/if}
    {#if group_def}
        {#if link}
            <div class="gn-hbtn nodrag">
                <Button
                    variant="ghost"
                    size="xs"
                    icon={missing ? 'lucide:link-2-off' : 'lucide:link'}
                    tooltip={link_title}
                    aria_label={link_title}
                    disabled={missing || editor.readonly}
                    onclick={stop(() => makeLocal(editor, id))}
                />
            </div>
        {:else if users > 1}
            <div class="gn-hbtn nodrag">
                <Button
                    variant="outline"
                    size="xs"
                    tooltip={tip(['{n} instance shares this group. Click to make this one a separate copy.', '{n} instances share this group. Click to make this one a separate copy.'], { n: users })}
                    aria_label={t(['Make unique ({n} user)', 'Make unique ({n} users)'], { n: users })}
                    disabled={editor.readonly}
                    onclick={stop(() => makeUnique(editor, id))}
                >{users}</Button>
            </div>
        {/if}
        <div class="gn-hbtn nodrag">
            <Button
                variant="ghost"
                size="xs"
                icon="lucide:log-in"
                tooltip={tip('Edit group ({key})', { key: t('Tab', null, 'key') })}
                aria_label={t('Edit group')}
                onclick={stop(() => enterGroup(editor, id))}
            />
        </div>
    {/if}
    {#if data.mute}
        <span class="gn-time" data-tooltip={tip('Muted ({key}): passes its inputs through instead of running', { key: t('M', null, 'key') })}>{t('muted')}</span>
    {:else if node_state?.status === 'held'}
        <!-- A side-effect node, or one live runs hold (live false), is never cached, so a Run
             doesn't free it (docs/graph/execution/caching-and-live-runs.md#live-runs). -->
        <span class="gn-time gn-held" data-tooltip={def?.side_effects ? tip('Not run live: it has side effects, so it runs only with Run, each time') : def?.live === false ? tip("Not run live: it's seen or heard as it runs, so it runs only with Run, each time") : tip('Not run live: it\'s slow. Run once to cache its result, and live runs reuse it')}>{t('needs a Run')}</span>
    {:else if node_state?.status === 'skipped'}
        <span class="gn-time" data-tooltip={tip("Not run: it's on a route a switch didn't take")}>{t('skipped')}</span>
    {:else if node_state?.status === 'done' && !node_state.cached && node_state.duration_ms !== undefined}
        <span class="gn-time" data-tooltip={tip('Run time')}>{node_state.duration_ms < 1 ? t('<{time}', { time: milliseconds(1) }) : milliseconds(node_state.duration_ms)}</span>
    {/if}
    {#if !data.mute && node_state?.status === 'done' && (node_state.cached || node_state.stored)}
        <div
            class="gn-cached"
            class:gn-cached--hit={node_state.cached}
            role="img"
            aria-label={node_state.cached ? t('Cached result reused') : t('Result cached')}
            data-tooltip={node_state.cached
                ? tip('Reused the cached result of an earlier run with the same inputs')
                : tip('Result cached: the next run reuses it while its inputs stay the same')}
        ><Icon icon={node_state.cached ? 'lucide:database-zap' : 'lucide:database'} size="0.9em" colour="currentColor" /></div>
    {/if}
    {#if asking}
        <div class="gn-hbtn gn-asking win-asking nodrag">
            <Button
                variant="ghost"
                size="xs"
                icon="lucide:shield-question"
                tooltip={tip('Waiting for your answer: open Notifications')}
                aria_label={t('Waiting for your answer')}
                onclick={stop(openNotifications)}
            />
        </div>
    {/if}
    {#if runnable}
        <div class="gn-hbtn gn-run nodrag">
            <Button
                variant="ghost"
                size="xs"
                icon="lucide:play"
                tooltip={tip('Run to here: run this node and what it needs, and show its outputs')}
                aria_label={t('Run to here')}
                onclick={stop(run_to_here)}
            />
        </div>
    {/if}

    {@render children()}
</div>

<style>

    .gn-header {
        position:      relative;
        display:       flex;
        align-items:   center;
        gap:           var(--space-2xs);
        height:        var(--ne-row-height);
        padding-block:       0;
        padding-inline:       var(--space-2xs) var(--space-xs);
        border-radius: calc(var(--ne-node-radius) - 1px) calc(var(--ne-node-radius) - 1px) 0 0;
        background:    color-mix(in srgb, var(--gn-header) 75%, var(--ne-node-bg));
        color:         var(--primitive-neutral-0, #fff);
        font-weight:   var(--font-weight-semibold);
    }

    :global(.gn--collapsed) > .gn-header { border-radius: calc(var(--ne-node-radius) - 1px); }

    /* Header buttons: the node is dragged by its header, so they opt out (nodrag). */
    .gn-hbtn {
        display:     flex;
        flex-shrink: 0;
    }

    /* Run to Here shows on the node under the pointer, a selected one, or the one it ran to. */
    .gn-hbtn.gn-run { display: none; }
    :global(.gn:hover) .gn-hbtn.gn-run,
    :global(.gn--selected) .gn-hbtn.gn-run,
    :global(.gn--reached) .gn-hbtn.gn-run { display: flex; }

    .gn-asking {
        border-radius: var(--radius-sm);
        color:         var(--colour-feedback-warning);
    }

    .gn-icon {
        display:     flex;
        flex-shrink: 0;
        opacity:     0.9;
    }

    /* The title keeps a few letters' room, so the run's time, a mark or Run to Here never squeeze it
       to one: they give way first, the time cut short. */
    .gn-title {
        flex:          1 1 0;
        min-width:     min(4.5em, 40%);
        white-space:   nowrap;
        overflow:      hidden;
        text-overflow: ellipsis;
    }

    .gn-rename {
        flex:        1;
        min-width:   0;
        color:       var(--colour-text-primary);
        font-weight: var(--font-weight-regular);
    }

    .gn-time {
        flex:          0 1 auto;
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        font-weight:   var(--font-weight-regular);
        opacity:       0.8;
        white-space:   nowrap;
    }

    .gn-cached {
        display:     flex;
        flex-shrink: 0;
        opacity:     0.65;
    }

    .gn-cached--hit { opacity: 1; }

</style>
