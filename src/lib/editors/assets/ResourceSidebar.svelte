<!-- The Resource Manager's sidebar (N, docs/editors/resource-manager.md#sidebar-n): the selected
     resource's name, what it is, Open (an image's Copy Reference and Save As beside it), its
     catalogue, a font's files, and whether it's an asset, with the asset's metadata when it is one, and what uses
     it. A workflow asset also lists its inputs and outputs, what a model reads when it's used as a
     tool, and a prompt its variables and text. Settings inside a
     resource (an agent's model, a skill's instructions, a prompt's template) are edited where it
     opens, not here. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { socketType, typeLabel } from '#lib/graph/registry.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { keptImageItems } from '#lib/graph/images.svelte.ts';
    import { askUnlock } from '#lib/graph/workflow.svelte.ts';
    import { when } from '#lib/app/when.ts';
    import { homeDashboard, setHome } from '#lib/editors/dashboard/dashboards.svelte.ts';
    import { duplicateTheme } from '#lib/editors/theme/themes.svelte.ts';
    import AssetSection from './AssetSection.svelte';
    import FontFiles from './FontFiles.svelte';
    import { NEVER, resourceTarget } from './asset-target.ts';
    import { library } from './library.svelte.ts';
    import { catalogueChoices, pickCatalogue } from './catalogues.svelte.ts';
    import { appendAsset } from './asset-libraries.svelte.ts';
    import { changeAssetMeta, deleteTip, deleteWhyNot, renameResource, setCatalogue, usage, type Resource } from './resources.svelte.ts';
    import { kindOf } from '#lib/app/kinds.ts';

    interface Props {
        resource: Resource | undefined;
        /** How many are selected: with several, none is shown. */
        count:    number;
        onopen:   (r: Resource) => void;
        ondelete: (r: Resource) => void;
    }

    let { resource, count, onopen, ondelete }: Props = $props();

    const sides = [
        { side: 'inputs', title: () => t('Inputs') },
        { side: 'outputs', title: () => t('Outputs') }
    ] as const;

    const catalogues = $derived(catalogueChoices());

    const catalogue = $derived(resource?.catalogue && library.catalogues.some((c) => c.id === resource!.catalogue) ? resource.catalogue : '');

    const OPEN_LABEL: Record<string, () => string> = {
        workflow: () => t('Open in Node Editor'),
        behaviour: () => t('Open in Node Editor'),
        agent: () => t('Open in Agents Editor'),
        skill: () => t('Open in Skills Editor'),
        prompt: () => t('Open in Prompts Editor'),
        dashboard: () => t('Open in Dashboard Editor'),
        layout: () => t('Open in Layout Editor'),
        workspace: () => t('Add as Tab'),
        theme: () => t('Duplicate'),
        image: () => t('View Full Size')
    };

    const iface = $derived(resource?.libraryAsset?.interface ?? resource?.prompt?.interface ?? resource?.item?.interface);
    // A prompt's Text output is named by the engine, so it's translated; the rest are the user's.
    const engineNamed = (side: string) => !!resource?.prompt && side === 'outputs';

    const users = $derived(resource ? (usage.users[resource.key] ?? []) : []);

    /** When it last changed, in seconds, as `when` takes it. */
    const changed = $derived.by(() => {
        const ms = resource?.updated ? Date.parse(resource.updated) : NaN;
        return Number.isNaN(ms) ? null : ms / 1000;
    });

</script>

<div class="rs nowheel" role="complementary" aria-label={t('Resource')}>
    {#if count > 1}
        <div class="rs-muted">{t(['{n} resource selected.', '{n} resources selected.'], { n: count })}</div>
    {:else if !resource}
        <div class="rs-muted">{t('Select something to see its details.')}</div>
    {:else}
        {#key resource.key}
            <TextField
                compact
                label={t('Name')}
                disabled={resource.locked || !!resource.library}
                value={resource.name}
                onchange={(e) => renameResource(resource, (e.currentTarget as HTMLInputElement).value)}
                onkeydown={(e) => { e.stopPropagation(); if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur(); }}
            />
        {/key}
        <div class="rs-row">
            <div class="rs-muted">{resource.sub}</div>
            <div class="rs-actions">
                {#if resource.image}
                    {#each keptImageItems(resource.key) as item (item.id)}
                        <Button size="xs" compact variant="ghost" icon={item.icon} tooltip={item.label} onclick={item.onclick}></Button>
                    {/each}
                {/if}
                {#if resource.item}
                    {@const item = resource.item}
                    <Button size="xs" compact variant="outline" icon="lucide:copy-plus" tooltip={tip('Copy it into this install, with what it uses in its library, to change it there')} onclick={() => void appendAsset(item)}>{t('Append')}</Button>
                {:else if resource.theme}
                    {@const theme = resource.theme}
                    <Button size="xs" compact variant="outline" icon="lucide:copy" tooltip={theme.built_in ? tip('A copy to change: a built-in theme is read only') : tip('A copy, named after it')} onclick={() => void duplicateTheme(theme)}>{t('Duplicate')}</Button>
                {:else if !resource.font}
                    <Button size="xs" compact variant="outline" icon={resource.image ? 'lucide:maximize-2' : 'lucide:external-link'} onclick={() => onopen(resource)}>{OPEN_LABEL[resource.kind]()}</Button>
                {/if}
            </div>
        </div>

        {#if resource.library}
            <div class="rs-note">{t('In the library “{name}”, which is read only: append it to change it here.', { name: resource.library.name })}{#if resource.item?.catalogue_path}{' '}{t('Filed there in {path}.', { path: resource.item.catalogue_path.replaceAll('/', ' › ') })}{/if}</div>
        {/if}
        {#if resource.locked && resource.workflow}
            <div class="rs-row rs-note">
                <div>{t('“{name}” is locked: nothing can change it.', { name: resource.workflow.name })}</div>
                <Button size="xs" compact variant="ghost" icon="lucide:lock-open" tooltip={tip('Unlock “{name}” so it can be changed', { name: resource.workflow.name })} onclick={() => resource.workflow && askUnlock(resource.workflow.id, resource.workflow.name)}>{t('Unlock')}</Button>
            </div>
        {/if}
        {#if resource.workflow && !resource.workflow.saved}
            <div class="rs-note">{t('Not saved yet: save “{name}” to use it elsewhere.', { name: resource.workflow.name })}</div>
        {:else if resource.unsaved}
            <div class="rs-note">{t('“{name}” has unsaved changes. Everything else uses the saved version.', { name: resource.workflow?.name ?? '' })}</div>
        {/if}

        <div class="rs-section" inert={resource.locked || !!resource.library}>
            <Select
                compact
                label={t('Catalogue')}
                options={catalogues}
                value={catalogue}
                disabled={resource.workflow && !resource.workflow.root && !resource.asset}
                onchange={(o) => o && o.value !== catalogue && void pickCatalogue(o.value, (id) => id !== (catalogue || null) && setCatalogue(resource, id))}
            />
        </div>

        {#key resource.key}
            {#if resource.image}
                <TextArea
                    compact
                    label={t('Description')}
                    value={resource.description}
                    onchange={(e) => changeAssetMeta(resource, { description: (e.currentTarget as HTMLTextAreaElement).value })}
                    onkeydown={(e) => e.stopPropagation()}
                />
                <div class="rs-muted">{NEVER.image}</div>
            {:else}
                <AssetSection target={resourceTarget(resource)} with_catalogue={false} />
            {/if}
        {/key}

        {#if resource.font}<FontFiles font={resource.font} />{/if}

        {#if iface}
            {#each sides as s (s.side)}
                <div class="rs-section">
                    <div class="rs-head">{s.title()}</div>
                    {#each iface[s.side] as sock (sock.id)}
                        <!-- The user's names and descriptions, or a prompt's Text, the engine's. -->
                        {@const own = !engineNamed(s.side)}
                        {@const description = own ? sock.description : tip.engine(sock.description)}
                        <div class="rs-socket" translate={own ? 'no' : undefined} data-tooltip={description || undefined}>
                            <span class="rs-dot" style="--rs-dot: {socketType(sock.type).colour}"></span>
                            <div class="rs-sock-name">{own ? sock.name : t.engine(sock.name)}</div>
                            <div class="rs-sock-type" translate="yes">{typeLabel(socketType(sock.type))}</div>
                        </div>
                        {#if description}<div class="rs-sock-desc" translate={own ? 'no' : undefined}>{description}</div>{/if}
                    {:else}
                        <div class="rs-muted">{t('None')}</div>
                    {/each}
                </div>
            {/each}
        {/if}

        {#if resource.skill?.tools.length}
            <div class="rs-section">
                <div class="rs-head">{t('Tools it brings')}</div>
                {#each resource.skill.tools as tool (tool)}<div class="rs-muted">{tool}</div>{/each}
            </div>
        {/if}

        {#if usage.read && !resource.library}
            <div class="rs-section">
                <div class="rs-head">{t('Users')}</div>
                {#each users as u (u.kind + u.key)}
                    <div class="rs-socket">
                        <div class="rs-sock-name">{u.name}</div>
                        <div class="rs-sock-type">{kindOf(u.kind).label}</div>
                    </div>
                {:else}
                    <div class="rs-muted">{t('Nothing saved uses it.')}</div>
                {/each}
            </div>
        {/if}

        {#if changed}
            <div class="rs-muted">{t('Changed {when}', { when: when(changed) })}</div>
        {/if}

        {#if resource.prompt?.problem}
            <div class="rs-note">{resource.prompt.problem}</div>
        {/if}

        <div class="rs-actions">
            {#if resource.dashboard}
                {@const key = resource.dashboard.key}
                <Button size="xs" compact variant="ghost" icon="lucide:house" disabled={homeDashboard() === key} tooltip={homeDashboard() === key ? tip('Home shows this dashboard') : tip('Show it on the Home tab')} onclick={() => setHome(key)}>{t('Set as Home')}</Button>
            {/if}
            <Button
                size="xs" compact variant="ghost" icon="lucide:trash-2"
                disabled={!!deleteWhyNot(resource)}
                tooltip={deleteWhyNot(resource) ?? deleteTip(resource)}
                onclick={() => ondelete(resource)}
            >{t('Delete')}</Button>
        </div>
    {/if}
</div>

<style>

    .rs {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

    .rs-row {
        display:         flex;
        align-items:     center;
        justify-content: space-between;
        gap:             var(--space-xs);
    }

    .rs-actions {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .rs-muted { color: var(--colour-text-tertiary); }

    .rs-note {
        padding:       var(--space-2xs) var(--space-xs);
        border-radius: var(--radius-sm);
        background:    color-mix(in srgb, var(--colour-feedback-warning) 14%, transparent);
        color:         var(--colour-text-primary);
    }

    .rs-section {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .rs-head {
        padding-bottom: var(--space-2xs);
        border-bottom:  var(--border-width-sm) solid var(--colour-border-default);
        color:          var(--colour-text-secondary);
        font-weight:    var(--font-weight-semibold);
    }

    .rs-socket {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .rs-dot {
        flex-shrink:   0;
        width:         0.625rem;
        height:        0.625rem;
        border-radius: var(--radius-circle);
        background:    var(--rs-dot);
    }

    .rs-sock-name { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .rs-sock-type { color: var(--colour-text-tertiary); }
    .rs-sock-desc { padding-inline-start: calc(0.625rem + var(--space-2xs)); color: var(--colour-text-secondary); }

    .rs-actions { display: flex; justify-content: flex-end; gap: var(--space-2xs); }

</style>
