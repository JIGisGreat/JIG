<!-- The Skills editor's list (T): search, New Folder and New Skill, then every skill filed in its
     folder (`FolderTree.svelte`), with its description and the unsaved dot. -->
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
    import { library, type SkillAsset } from '#lib/editors/assets/library.svelte.ts';
    import { skillsSpace } from './show.ts';
    import type { SkillFields } from './skills.svelte.ts';

    interface Props {
        area:     AreaLeaf;
        rows:     FolderRow[];
        byKey:    Map<string, SkillAsset>;
        selected: string | undefined;
        picking:  Picking;
        /** The folder tree, for the menus' folder actions. */
        tree?:    FolderTree;
        onadd:    () => void;
        oncontextmenu: (s: SkillAsset, e: MouseEvent) => void;
    }

    let { area, rows, byKey, selected, picking, tree = $bindable(), onadd, oncontextmenu }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = skillsSpace(area);

</script>

<div class="sk-list nowheel">
    <div class="sk-search">
        <SearchInput compact fill aria_label={t('Search skills')} bind:value={space.query} />
        <Button size="xs" compact variant="ghost" icon="lucide:folder-plus" aria_label={t('New Folder')} tooltip={tip('New Folder (inside the selected one)')} onclick={() => void tree?.addFolder()} />
        <Button size="xs" compact variant="ghost" icon="lucide:plus" tooltip={tip('New skill')} onclick={onadd} />
    </div>
    <FolderTree bind:this={tree} {area} type="skills" {rows} {selected} {picking} label={t('Skills')}
        empty={library.loaded ? (space.query ? t('No skills match.') : t('No skills yet.')) : t('Loading…')}
        name={(key) => byKey.get(key)?.name ?? key}
        oncontextmenu={(key, e) => { const sk = byKey.get(key); if (sk) oncontextmenu(sk, e); }}>
        {#snippet item(key)}
            {@const sk = byKey.get(key)!}
            {@const d = findDraft<SkillFields>(sk.key)}
            <div class="sk-icon"><Icon icon="lucide:book-open" size="1rem" colour="currentColor" /></div>
            <div class="sk-text">
                <div class="sk-name">{d?.dirty ? d.doc.name : sk.name}{#if d?.dirty}<span class="sk-dot" data-tooltip={tip('Unsaved changes')}> ●</span>{/if}</div>
                <div class="sk-desc">{sk.description || ' '}</div>
            </div>
        {/snippet}
    </FolderTree>
</div>

<style>

    .sk-list {
        display:        flex;
        flex-direction: column;
        min-height:     0;
    }

    .sk-search {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        padding:     var(--space-xs);
    }

    .sk-icon {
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

    .sk-text { display: flex; flex-direction: column; min-width: 0; flex: 1; }

    .sk-name,
    .sk-desc {
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

    .sk-name { font-weight: var(--font-weight-semibold); }
    .sk-desc { color: var(--colour-text-secondary); }
    .sk-dot  { color: var(--colour-feedback-warning); }

</style>
