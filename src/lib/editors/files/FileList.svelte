<!-- The File Browser's List and Tree displays: a row per file with its columns, and in the Tree,
     the folders opening in place under their arrows. Only the rows in view are drawn once there
     are many (ListView's `items`), so a folder of 200,000 scrolls as one of ten. -->
<script lang="ts">

    import Icon from '#lib/components/Icon.svelte';
    import ListCell from '#lib/components/ListCell.svelte';
    import ListRow from '#lib/components/ListRow.svelte';
    import ListView from '#lib/components/ListView.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import TreeArrow from '#lib/components/TreeArrow.svelte';
    import { columnsMenu, sortBy, sortedBy } from '#lib/app/list-view.ts';
    import type { Browser } from './browser.svelte.ts';
    import { columnItems } from './file-menus.ts';
    import { dragover, dragstart, drop, finishRename, renameKey } from './file-ops.ts';
    import { fileIcon, fileType, fmtDate } from './files.svelte.ts';
    import { bytes } from '#lib/utils/bytes.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        b: Browser;
    }

    let { b }: Props = $props();

    // Read once for every row, not through the Browser's getters per row (900 rows in a tree).
    const tree = $derived(b.tree);
    const picked = $derived(b.picked);
    const drop_target = $derived(b.drop_target);
    const renaming = $derived(b.renaming);
    const open_folders = $derived(new Set(b.open_folders));
    const count = $derived(b.rows.length);

    /** How far each level of the tree moves a row along: ListView's icon column and its gap. */
    const STEP = '(1.25rem + var(--space-xs))';

</script>

<ListView
    bind:this={b.list}
    label={t('Files')}
    multiselectable
    columns={b.columns}
    sorted={(by) => sortedBy(b.area, b.sort, by)}
    onsort={(by) => sortBy(b.area, b.sort, by)}
    inset="var(--space-2xs)"
    onhead_contextmenu={(e) => columnsMenu(e, columnItems(b))}
    onresize={(key, width) => b.resize({ [key]: width })}
    items={b.rows}
    key={(r) => r.entry.path}
>
    {#snippet row({ entry, depth }, i)}
        {@const selected = picked.has(entry.path)}
        {@const opened = open_folders.has(entry.path)}
        <ListRow
            {selected}
            drop={drop_target === entry.path}
            dim={b.dim(entry)}
            data-path={entry.path}
            role="option"
            aria-selected={selected}
            aria-setsize={count}
            aria-posinset={i + 1}
            aria-level={tree ? depth + 1 : undefined}
            aria-expanded={tree && entry.kind === 'folder' ? opened : undefined}
            tabindex={-1}
            draggable={renaming !== entry.path}
            data-tooltip={entry.path}
            style="--fb-depth: {depth}"
            onclick={(e) => b.click(e, entry)}
            ondblclick={() => b.open(entry)}
            oncontextmenu={(e) => b.openMenu(e, entry)}
            ondragstart={(e) => dragstart(b, e, entry)}
            ondragover={(e) => entry.kind === 'folder' && dragover(b, e, entry.path)}
            ondragleave={() => drop_target === entry.path && (b.drop_target = null)}
            ondrop={(e) => entry.kind === 'folder' && drop(b, e, entry.path)}
        >
            {#if !tree}
                <Icon icon={fileIcon(entry)} size="1rem" colour={entry.kind === 'folder' ? 'var(--colour-primary)' : 'currentColor'} />
            {:else if entry.kind === 'folder'}
                <!-- The arrow sits under the icon of the folder holding it, so it's in the icon's column, moved along. -->
                <div class="fb-twist">
                    <TreeArrow open={opened} size="0.875rem" box="1.25rem" tooltip={opened ? tip('Close ({key})', { key: t('Left', null, 'key') }) : tip('Open ({key})', { key: t('Right', null, 'key') })} ontoggle={() => b.toggle(entry.path)} />
                </div>
            {:else}
                <div></div>
            {/if}
            <ListCell primary data-column="name" style={tree ? `padding-left: calc(${depth} * ${STEP})` : undefined}>
                {#if tree}
                    <Icon icon={fileIcon(entry)} size="1rem" colour={entry.kind === 'folder' ? 'var(--colour-primary)' : 'currentColor'} />
                {/if}
                {#if renaming === entry.path}
                    <div class="fb-rename">
                        <TextField compact aria_label={t('New name')} bind:value={b.new_name} onkeydown={(e) => renameKey(b, e)} onblur={() => void finishRename(b)} />
                    </div>
                {:else}
                    <div class="fb-name">{entry.name}</div>
                {/if}
            </ListCell>
            {#each b.columns as c (c.key)}
                {#if c.key === 'type'}
                    <ListCell text={fileType(entry)} data-column="type" />
                {:else if c.key === 'size'}
                    <ListCell text={entry.kind === 'folder' || entry.size == null ? '' : bytes(entry.size)} align="right" />
                {:else}
                    <ListCell text={fmtDate(entry.modified)} align="right" />
                {/if}
            {/each}
        </ListRow>
    {/snippet}
</ListView>

<style>

    .fb-rename { flex: 1; min-width: 0; }

    .fb-name {
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    /* The tree: each level moves a row's name along by the icon's column (with the gap, STEP), and
       its arrow, in that column, the same, so a folder's arrow sits under the icon of the one
       holding it. */

    .fb-twist {
        position:  relative;
        z-index:   var(--z-raised);
        display:   flex;
        translate: calc(var(--fb-depth) * (1.25rem + var(--space-xs))) 0;
    }

</style>
