<script lang="ts">

    import Icon from './Icon.svelte';
    import TreeArrow from './TreeArrow.svelte';

    export interface TreeNode {
        id:        string;
        label:     string;
        icon?:     string;
        children?: TreeNode[];
        href?:     string;
        disabled?: boolean;
    }

    interface Props {
        nodes:      TreeNode[];
        expanded?:  string[];
        selected?:  string;
        onselect?:  (node: TreeNode) => void;
        ontoggle?:  (id: string, open: boolean) => void;
    }

    let {
        nodes,
        expanded = $bindable<string[]>([]),
        selected = $bindable(''),
        onselect,
        ontoggle,
    }: Props = $props();

    function is_expanded(id: string) {
        return expanded.includes(id);
    }

    function toggle(node: TreeNode) {
        if (!node.children?.length) return;
        if (is_expanded(node.id)) {
            expanded = expanded.filter(e => e !== node.id);
            ontoggle?.(node.id, false);
        } else {
            expanded = [...expanded, node.id];
            ontoggle?.(node.id, true);
        }
    }

    function select(node: TreeNode) {
        if (node.disabled) return;
        selected = node.id;
        onselect?.(node);
        if (node.children?.length) toggle(node);
    }


</script>

{#snippet render_node(node: TreeNode, depth: number)}
    {@const has_children = !!node.children?.length}
    {@const open = is_expanded(node.id)}

    <li
        role="treeitem"
        aria-expanded={has_children ? open : undefined}
        aria-selected={selected === node.id}
        aria-disabled={node.disabled}
        aria-level={depth}
    >
        {#if node.href && !node.disabled}
            <a
                class="tv-row"
                class:tv-selected={selected === node.id}
                href={node.href}
                style="padding-inline-start: calc({depth - 1} * 1.25rem);"
                onclick={() => select(node)}
            >
                <TreeArrow {open} leaf={!has_children} size="0.875rem" />
                {#if node.icon}
                    <Icon icon={node.icon} size="0.875rem" colour="currentColor" />
                {/if}
                <span class="tv-label">{node.label}</span>
            </a>
        {:else}
            <button
                type="button"
                class="tv-row"
                class:tv-selected={selected === node.id}
                class:tv-disabled={node.disabled}
                style="padding-inline-start: calc({depth - 1} * 1.25rem);"
                disabled={node.disabled}
                onclick={() => select(node)}
            >
                <TreeArrow {open} leaf={!has_children} size="0.875rem" />
                {#if node.icon}
                    <Icon icon={node.icon} size="0.875rem" colour="currentColor" />
                {/if}
                <span class="tv-label">{node.label}</span>
            </button>
        {/if}

        {#if has_children && open}
            <ul role="group">
                {#each node.children! as child}
                    {@render render_node(child, depth + 1)}
                {/each}
            </ul>
        {/if}
    </li>
{/snippet}

<ul class="tv-root" role="tree">
    {#each nodes as node}
        {@render render_node(node, 1)}
    {/each}
</ul>

<style>

    .tv-root,
    .tv-root :global(ul) {
        list-style: none;
        margin:     0;
        padding:    0;
    }

    .tv-row {
        display:         flex;
        align-items:     center;
        width:           100%;
        gap:             var(--space-2xs);
        padding-top:     var(--space-2xs);
        padding-bottom:  var(--space-2xs);
        padding-inline-end:   var(--space-sm);
        border-radius:   calc(var(--radius-sm) * var(--list-item-roundness));
        border:          none;
        background:      var(--colour-list-item-inner);
        font-family:     inherit;
        font-size:       var(--font-size-sm);
        text-align:      start;
        text-decoration: none;
        cursor:          pointer;
        color:           var(--colour-list-item-text);
        user-select:     none;
        outline:         none;
        box-sizing:      border-box;
        transition:      background var(--duration-fast) var(--ease-out),
                         color      var(--duration-fast) var(--ease-out);
    }

    .tv-row:hover { background: var(--colour-state-hover); }

    .tv-row:focus-visible {
        box-shadow: var(--shadow-focus-ring);
    }

    .tv-selected,
    .tv-selected:hover {
        background:  var(--colour-list-item-inner-selected);
        color:       var(--colour-list-item-text-selected);
        font-weight: var(--font-weight-semibold);
    }

    .tv-disabled {
        opacity:        0.45;
        pointer-events: none;
    }

    .tv-label {
        flex:            1;
        min-width:       0;
        overflow:        hidden;
        text-overflow:   ellipsis;
        white-space:     nowrap;
        text-decoration: none;
        color:           inherit;
    }

</style>
