<!-- The Group tab's Asset section (docs/library/assets.md): Blender's Mark as Asset / Clear Asset
     for the group on the canvas (at the top level, the whole workflow), and its metadata, as
     every sidebar shows it (`AssetSection`). For a linked group, where it comes from. -->
<script lang="ts">

    import AssetSection from '#lib/editors/assets/AssetSection.svelte';
    import { groupTarget } from '#lib/editors/assets/asset-target.ts';
    import { useEditor, useWorkflow } from './context.ts';
    import { linkedFrom } from '#lib/editors/assets/library.svelte.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    const editor = useEditor();
    const wf = useWorkflow();

    const gid    = $derived(editor.groupId);
    const def    = $derived(editor.groups[gid]);
    const source = $derived(def?.link ? linkedFrom(def.link) : '');

</script>

{#if def?.link}
    <div class="sb-section">
        <div class="sb-section-head"><span>{t('Asset')}</span></div>
        <div class="sb-muted">
            {t("Linked from {source}, as last saved. It can't be changed here: edit it there, or make the instance local.", { source })}
        </div>
        {#if editor.doc.missing[gid]}
            <div class="ap-missing">{t('Missing: {problem}.', { problem: editor.doc.missingWhy(gid) ?? '' })}</div>
        {/if}
    </div>
{:else}
    {#key gid}
        <AssetSection target={groupTarget(editor, gid, wf)}>
            {#if def?.asset && !wf.persisted}
                <div class="sb-muted">{t('Save the workflow to use this asset in other workflows.')}</div>
            {:else if def?.asset && wf.dirty}
                <div class="sb-muted">{t('Other workflows use the saved version.')}</div>
            {/if}
        </AssetSection>
    {/key}
{/if}

<style>

    .ap-missing { color: var(--colour-feedback-error-text); }

</style>
