<!-- The Containers editor's dialogs (docs/editors/containers/managing.md#asked-first): what the
     engine asks to confirm before deleting data, Remove Container's (stopping it first, its volumes
     too), Pull Image's, New Network's and New Volume's. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Checkbox from '#lib/components/Checkbox.svelte';
    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import Modal from '#lib/components/Modal.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { createNetwork, createVolume, removeContainer } from './container-actions.ts';
    import type { ContainersView } from './containers-view.svelte.ts';

    interface Props {
        cv: ContainersView;
    }

    let { cv }: Props = $props();

    let force = $state(false);
    let volumes = $state(false);
    let name = $state('');
    let driver = $state('');

    // Each dialog starts empty.
    $effect(() => {
        void cv.dialog;
        force = false;
        volumes = false;
        name = '';
        driver = '';
    });

    function answer(yes: boolean) {
        const a = cv.asking;
        cv.asking = null;
        a?.resolve(yes);
    }

    const close = () => (cv.dialog = null);

    async function remove() {
        const c = cv.removing;
        close();
        if (c) await removeContainer(c.id, force, volumes);
    }

    async function make() {
        const kind = cv.dialog;
        close();
        if (kind === 'pull') cv.pull(name.trim());
        else if (kind === 'network') await createNetwork(name.trim(), driver.trim());
        else if (kind === 'volume') await createVolume(name.trim(), driver.trim());
    }

    const running = $derived(cv.removing?.state === 'running' || cv.removing?.state === 'paused');

</script>

{#if cv.asking}
    {@const ask = cv.asking}
    <ConfirmDialog open title={ask.title} description={ask.description} variant="danger" confirm_label={ask.label}
        onconfirm={() => answer(true)} oncancel={() => answer(false)} onclose={() => answer(false)} />
{/if}

{#if cv.dialog === 'remove' && cv.removing}
    <ConfirmDialog open title={t('Remove Container {name}?', { name: cv.removing.name })} variant="danger" confirm_label={t('Remove')}
        description={volumes ? t('The container and its anonymous volumes are deleted, with their data. This can’t be undone.') : t('The container is deleted; its image and named volumes stay. This can’t be undone.')}
        confirm_disabled={running && !force} onconfirm={() => void remove()} oncancel={close} onclose={close}>
        <div class="cd-options">
            {#if running}<Checkbox label={t('Stop it first (Force)')} checked={force} onchange={(v) => (force = v)} tooltip={tip('It’s running: removing it stops it')} />{/if}
            <Checkbox label={t('Its anonymous volumes too')} checked={volumes} onchange={(v) => (volumes = v)} />
        </div>
    </ConfirmDialog>
{/if}

{#if cv.dialog === 'pull' || cv.dialog === 'network' || cv.dialog === 'volume'}
    {@const pulling = cv.dialog === 'pull'}
    <Modal open size="sm" title={pulling ? t('Pull Image') : cv.dialog === 'network' ? t('New Network') : t('New Volume')} onclose={close}>
        <form class="cd-form" onsubmit={(e) => { e.preventDefault(); void make(); }}>
            <TextField caret={!pulling} label={pulling ? t('Image') : t('Name')} value={name} oninput={(e) => (name = (e.currentTarget as HTMLInputElement).value)}
                placeholder={pulling ? t('nginx:latest') : cv.dialog === 'volume' ? t('Docker gives one') : ''}
                helper={pulling ? tip('Its name, and a tag (latest when none): from Docker Hub unless it names a registry') : undefined} />
            {#if !pulling}
                <TextField label={t('Driver')} value={driver} placeholder={cv.dialog === 'network' ? t('bridge') : t('local')} oninput={(e) => (driver = (e.currentTarget as HTMLInputElement).value)} />
            {/if}
            <div class="cd-buttons">
                <Button variant="ghost" onclick={close}>{t('Cancel')}</Button>
                <Button variant="solid" type="submit" disabled={(pulling || cv.dialog === 'network') && !name.trim()}>{pulling ? t('Pull') : t('Create')}</Button>
            </div>
        </form>
    </Modal>
{/if}

<style>

    .cd-options,
    .cd-form {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

    .cd-buttons {
        display:         flex;
        justify-content: flex-end;
        gap:             var(--space-xs);
    }

</style>
