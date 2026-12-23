<!-- The Prompts editor's list (T): search, New Folder and New Prompt, then every prompt filed in its
     folder (`FolderTree.svelte`), with its description or variables, the unsaved dot and a template
     problem's warning. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import SearchInput from '#lib/components/SearchInput.svelte';
    import { findDraft } from '#lib/app/drafts.svelte.ts';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import type { Picking } from '#lib/app/picking.svelte.ts';
    import FolderTree from '#lib/editors/assets/FolderTree.svelte';
    import type { FolderRow } from '#lib/editors/assets/folders.ts';
    import { library, type PromptAsset } from '#lib/editors/assets/library.svelte.ts';
    import { promptsSpace } from '#lib/editors/agents/show.ts';
    import type { PromptFields } from './prompts.svelte.ts';

    interface Props {
        area:     AreaLeaf;
        rows:     FolderRow[];
        byKey:    Map<string, PromptAsset>;
        selected: string | undefined;
        picking:  Picking;
        /** The folder tree, for the menus' folder actions. */
        tree?:    FolderTree;
        icon:     string;
        onadd:    () => void;
        oncontextmenu: (p: PromptAsset, e: MouseEvent) => void;
    }

    let { area, rows, byKey, selected, picking, tree = $bindable(), icon, onadd, oncontextmenu }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = promptsSpace(area);

</script>

<div class="pr-list nowheel">
    <div class="pr-search">
        <SearchInput compact fill aria_label={t('Search prompts')} bind:value={space.query} />
        <Button size="xs" compact variant="ghost" icon="lucide:folder-plus" aria_label={t('New Folder')} tooltip={tip('New Folder (inside the selected one)')} onclick={() => void tree?.addFolder()} />
        <Button size="xs" compact variant="ghost" icon="lucide:plus" tooltip={tip('New prompt')} onclick={onadd} />
    </div>
    <FolderTree bind:this={tree} {area} type="prompts" {rows} {selected} {picking} label={t('Prompts')}
        empty={library.loaded ? (space.query ? t('No prompts match.') : t('No prompts yet.')) : t('Loading…')}
        name={(key) => byKey.get(key)?.name ?? key}
        oncontextmenu={(key, e) => { const p = byKey.get(key); if (p) oncontextmenu(p, e); }}>
        {#snippet item(key)}
            {@const p = byKey.get(key)!}
            {@const d = findDraft<PromptFields>(p.key)}
            <div class="pr-icon"><Icon {icon} size="1rem" colour="currentColor" /></div>
            <div class="pr-text">
                <div class="pr-name">{d?.dirty ? d.doc.name : p.name}{#if d?.dirty}<span class="pr-dot" data-tooltip={tip('Unsaved changes')}> ●</span>{/if}</div>
                <div class="pr-desc">{p.description || (p.variables.length ? p.variables.map((v) => v.name).join(', ') : ' ')}</div>
            </div>
            {#if p.problem}
                <div class="pr-warn" role="img" aria-label={p.problem} data-tooltip={p.problem}><Icon icon="lucide:triangle-alert" size="0.9rem" colour="currentColor" /></div>
            {/if}
        {/snippet}
    </FolderTree>
</div>

<style>

    .pr-list {
        display:        flex;
        flex-direction: column;
        min-height:     0;
    }

    .pr-search {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        padding:     var(--space-xs);
    }

    .pr-icon {
        display:         flex;
        align-items:     center;
        justify-content: center;
        width:           2rem;
        height:          2rem;
        flex-shrink:     0;
        border-radius:   var(--radius-md);
        background:      var(--control-compact-bg-hover);
        color:           var(--colour-text-secondary);
    }

    .pr-text { display: flex; flex-direction: column; min-width: 0; flex: 1; }

    .pr-name,
    .pr-desc {
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

    .pr-name { font-weight: var(--font-weight-semibold); }
    .pr-desc { color: var(--colour-text-secondary); }
    .pr-warn { display: flex; color: var(--colour-feedback-warning); }
    .pr-dot  { color: var(--colour-feedback-warning); }

</style>
