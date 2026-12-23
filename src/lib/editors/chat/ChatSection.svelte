<!-- A Chats list section's heading (Pinned, Agents, Folders, Recent): it folds the section away, and
     a chat or folder dropped on it goes there. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import TreeArrow from '#lib/components/TreeArrow.svelte';
    import type { ChatListView } from './chat-list.svelte.ts';

    interface Props {
        cl:     ChatListView;
        id:     string;
        label:  string;
        icon:   string;
        count?: number;
        /** Chats (and, onto Folders, folders) can be dropped on it. */
        drop_target?: boolean;
        /** A button that adds to it. */
        add?:   { title: string; onclick: () => void };
    }

    let { cl, id, label, icon, count = 0, drop_target = false, add }: Props = $props();

</script>

<div
    class="cl-section"
    class:is-over={cl.over === id}
    role="button"
    tabindex="0"
    aria-expanded={!cl.isClosed(id)}
    onclick={() => cl.toggleSection(id)}
    onkeydown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); cl.toggleSection(id); } }}
    ondragover={(e) => drop_target && cl.dragover(e, id, id !== 'folders')}
    ondragleave={() => cl.over === id && (cl.over = null)}
    ondrop={(e) => drop_target && cl.drop(e, id)}
>
    <TreeArrow open={!cl.isClosed(id)} />
    <Icon {icon} size="0.8rem" colour="currentColor" />
    <div class="cl-section-label">{label}</div>
    {#if count}<div class="cl-count">{count}</div>{/if}
    {#if add}
        <div class="cl-section-add">
            <Button size="xs" compact variant="ghost" icon="lucide:plus" aria_label={add.title} tooltip={add.title}
                onclick={(e: MouseEvent) => { e.stopPropagation(); add.onclick(); }} />
        </div>
    {/if}
</div>

<style>

    .cl-section {
        display:       flex;
        align-items:   center;
        gap:           var(--space-2xs);
        min-height:    1.6rem;
        margin-top:    var(--space-xs);
        padding:       0 var(--space-2xs);
        border-radius: var(--radius-md);
        color:         var(--colour-text-secondary);
        font-size:     var(--font-size-xs);
        font-weight:   var(--font-weight-semibold);
        cursor:        default;
        user-select:   none;
    }

    .cl-section:hover         { color: var(--colour-text-primary); }
    .cl-section:focus-visible { outline: none; box-shadow: var(--shadow-focus-ring); }
    .cl-section-label         { flex: 1; }
    .cl-section-add           { display: flex; }

    .cl-section.is-over { background: color-mix(in srgb, var(--colour-primary) 16%, transparent); box-shadow: inset 0 0 0 1px var(--colour-primary); }

    .cl-count {
        color:                var(--colour-text-tertiary);
        font-size:            var(--font-size-xs);
        font-weight:          var(--font-weight-normal);
        font-variant-numeric: tabular-nums;
    }

</style>
