<!-- The Containers editor's sidebar (docs/editors/containers/editor.md#the-sidebar): the selected
     item's status and settings, or Add Container's
     form. The kinds and the host's details, which engine answers on which socket, are the
     toolbar's (`KindsPanel.svelte`). -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import EditorSidebar from '#lib/app/EditorSidebar.svelte';
    import AddContainer from './AddContainer.svelte';
    import ContainerPanel from './ContainerPanel.svelte';
    import { KIND_ICONS, kindOne } from './container-words.ts';
    import { containers, type Container, type Inspected, type Kind } from './containers.svelte.ts';
    import type { ContainersView } from './containers-view.svelte.ts';
    import ItemPanel from './ItemPanel.svelte';
    import RunPanel from './RunPanel.svelte';

    interface Props {
        cv: ContainersView;
    }

    let { cv }: Props = $props();

    const status = $derived(containers.status);

    // A container's Run tab, beside its own, while one is selected.
    const container = $derived(cv.space.kind === 'containers' && !cv.space.adding && cv.space.selected.containers && cv.detail ? (cv.detail as Inspected & Container) : null);
    const tabs = $derived([{ value: 'item', label: kindOne(cv.space.kind), icon: KIND_ICONS[cv.space.kind] }, ...(container ? [{ value: 'run', label: t('Run'), icon: 'lucide:play' }] : [])]);
    const tab = $derived(container && cv.space.tab === 'run' ? 'run' : 'item');

    const hint = (k: Kind) =>
        ({ containers: t('Select a container to see it here, or Add Container to make one.'), images: t('Select an image to see it here.'), networks: t('Select a network to see it here.'), volumes: t('Select a volume to see it here.') })[k];

</script>

<EditorSidebar area={cv.area} {tabs} {tab} ontab={(v) => (cv.space.tab = v as 'item' | 'run')} onclose={() => (cv.space.sidebar = false)}>
    <div class="cs">
        {#if !status?.available}
            <!-- The list says why. -->
        {:else if container && tab === 'run'}
            {#key container.id}<RunPanel {container} />{/key}
        {:else if cv.space.kind === 'containers' && cv.space.adding}
            <AddContainer {cv} />
        {:else if cv.detail && cv.space.selected[cv.space.kind]}
            {#if cv.space.kind === 'containers'}
                <ContainerPanel {cv} detail={cv.detail as Inspected & Container} />
            {:else}
                <ItemPanel {cv} detail={cv.detail} />
            {/if}
        {:else}
            <div class="cs-muted">{hint(cv.space.kind)}</div>
        {/if}
    </div>
</EditorSidebar>

<style>

    .cs {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-md);
    }

    .cs-muted { color: var(--colour-text-secondary); font-size: var(--font-size-sm); }

</style>
