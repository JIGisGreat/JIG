<!-- Preferences › Save & Load › Asset Libraries (docs/library/assets.md#asset-libraries), as
     Blender's File Paths › Asset Libraries: Essentials, JIG's own, then each folder or package
     added, its name and path changed in place. Their assets are browsed in the Resource Manager
     and offered in the Add menu, never changed. One whose packages a trusted signer didn't sign
     is asked about first (LibraryTrustDialog), and again, by its shield, when one of them isn't
     read: added or replaced since, or its signer no longer trusted. -->
<script lang="ts">

    import { onMount } from 'svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import type { TableColumn } from '#lib/components/Table.svelte';
    import { chooseFile } from '#lib/editors/files/file-dialog.svelte.ts';
    import {
        addAssetLibrary, assetLibraries, changeAssetLibrary, loadAssetLibraries, removeAssetLibrary, type AssetLibrary
    } from '#lib/editors/assets/asset-libraries.svelte.ts';
    import LibraryTrustDialog from './LibraryTrustDialog.svelte';
    import PrefSection from './PrefSection.svelte';
    import PrefTable from './PrefTable.svelte';

    onMount(() => void loadAssetLibraries());

    const columns: TableColumn[] = $derived([
        { key: 'name', label: t('Name'), width: '12rem' },
        { key: 'path', label: t('Path') },
        { key: 'count', label: t('Assets'), width: '5rem', align: 'right' },
        { key: 'actions', label: '', width: '6.5rem', align: 'right' }
    ]);

    const stop = (e: KeyboardEvent) => {
        e.stopPropagation();
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
    };

    /** A folder of assets, or a package (.jig), from the file dialog. */
    function pick(title: string, onpick: (path: string) => void) {
        chooseFile({ title, action: t('Use'), action_icon: 'lucide:library', mode: 'open', folders: true, extensions: ['.jig'], onpick });
    }

    function rename(l: AssetLibrary, value: string) {
        const name = value.trim();
        if (name && name !== l.name) void changeAssetLibrary(l.id, { name });
    }

</script>

<PrefSection id="asset-libraries" title={t('Asset Libraries')} description={tip('Folders of assets besides your own: laid out as JIG’s data folder keeps them (workflows, prompts, skills, agents, dashboards and widgets), or shared packages (.jig). Their assets are listed in the Resource Manager and the Add menu, and are never changed there: link a workflow or a prompt, or append anything to change your own copy. Essentials is the defaults JIG ships with.')}>
    {#snippet actions()}
        <Button size="sm" variant="ghost" icon="lucide:folder-plus" onclick={() => pick(t('Add Asset Library'), (path) => void addAssetLibrary('', path))}>{t('Add Library…')}</Button>
    {/snippet}
    <PrefTable {columns} rows={assetLibraries.list.map((l) => ({ ...l }) as unknown as Record<string, unknown>)} row_key="id" hoverable={false}>
        {#snippet cell(col, r)}
            {@const l = r as unknown as AssetLibrary}
            {#if col.key === 'name'}
                {#if l.builtin}
                    <div class="al-text">{t('Essentials')}</div>
                {:else}
                    <TextField compact aria_label={t('Name of {name}', { name: l.name })} value={l.name} onchange={(e) => rename(l, (e.currentTarget as HTMLInputElement).value)} onkeydown={stop} />
                {/if}
            {:else if col.key === 'path'}
                <div class="al-text al-path" class:al-missing={!l.found} translate="no" data-tooltip={!l.found ? tip('Not there: its assets are missing until it is') : l.problems.length ? l.problems.join('\n') : l.path}>{l.builtin ? t('Shipped with JIG') : l.path}</div>
            {:else if col.key === 'count'}
                <div class="al-text">{l.count}</div>
            {:else}
                <div class="al-actions">
                    {#if l.held.length}
                        <Button size="xs" variant="ghost" icon="lucide:shield-alert" aria_label={t('Allow the packages in {name} that aren’t read', { name: l.name })} tooltip={tip('Some of its packages aren’t read, as a trusted signer didn’t sign them: see who did, and allow them')} onclick={() => void changeAssetLibrary(l.id, { path: l.path })} />
                    {/if}
                    {#if !l.builtin}
                        <Button size="xs" variant="ghost" icon="lucide:folder-open" aria_label={t('Change the path of {name}', { name: l.name })} tooltip={tip('Point it at another folder or package; links into it keep working')} onclick={() => pick(t('Change “{name}”', { name: l.name }), (path) => void changeAssetLibrary(l.id, { path }))} />
                        <Button size="xs" variant="ghost" icon="lucide:trash-2" aria_label={t('Remove {name}', { name: l.name })} tooltip={tip('Stop offering its assets; the folder stays as it is')} onclick={() => void removeAssetLibrary(l.id)} />
                    {/if}
                </div>
            {/if}
        {/snippet}
    </PrefTable>
    <LibraryTrustDialog />
</PrefSection>

<style>

    .al-text {
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

    .al-path    { font-family: var(--font-family-mono, monospace); font-size: var(--font-size-xs); }
    .al-missing { color: var(--colour-feedback-error); }

    .al-actions {
        display:         flex;
        justify-content: flex-end;
        gap:             var(--space-3xs);
    }

</style>
