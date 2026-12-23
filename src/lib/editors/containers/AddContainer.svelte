<!-- Add Container's short form, in the sidebar (docs/editors/containers/managing.md#creating-one):
     an image that's here, its name, ports to publish and volumes and folders to mount as `docker
     run` writes them, environment as NAME=value lines, a restart policy, and whether to start it.
     The engine checks each and says which isn't one. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Autocomplete from '#lib/components/Autocomplete.svelte';
    import Button from '#lib/components/Button.svelte';
    import Select from '#lib/components/Select.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import TagInput from '#lib/components/TagInput.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { createContainer, type NewContainer } from './container-actions.ts';
    import { listPage, type Image } from './containers.svelte.ts';
    import type { ContainersView } from './containers-view.svelte.ts';

    interface Props {
        cv: ContainersView;
    }

    let { cv }: Props = $props();

    let form = $state<NewContainer>({ image: '', name: '', ports: [], volumes: [], environment: [], restart: 'no', start: true });
    let env = $state('');
    let busy = $state(false);

    // The images here, by their tags, to pick from.
    let tags = $state<string[]>([]);
    $effect(() => {
        void listPage('images', { offset: 0, limit: 500 }).then((p) => (tags = ((p?.items ?? []) as Image[]).flatMap((i) => i.tags)));
    });

    const RESTART = $derived([
        { value: 'no', label: t('No') },
        { value: 'always', label: t('Always') },
        { value: 'unless-stopped', label: t('Unless Stopped') },
        { value: 'on-failure', label: t('On Failure') }
    ]);

    async function create() {
        busy = true;
        const environment = env.split('\n').map((l) => l.trim()).filter(Boolean);
        const made = await createContainer({ ...form, image: form.image.trim(), name: form.name.trim(), environment });
        busy = false;
        if (!made) return;
        cv.space.adding = false;
        cv.select(made.id);
    }

</script>

<form class="ac" aria-label={t('Add Container')} onsubmit={(e) => { e.preventDefault(); void create(); }}>
    <div class="ac-title">{t('Add Container')}</div>
    <Autocomplete compact toggle label={t('Image')} placeholder={t('nginx:latest')} options={tags.map((value) => ({ value }))} value={form.image}
        helper={tip('An image that’s here: pull it first in Images')} onchange={(v) => { form.image = v; }} />
    <TextField compact label={t('Name')} placeholder={t('Docker gives one')} value={form.name} oninput={(e) => { form.name = (e.currentTarget as HTMLInputElement).value; }} />
    <TagInput compact label={t('Ports')} placeholder={t('8080:80')} value={form.ports} onchange={(v) => { form.ports = v; }} />
    <TagInput compact label={t('Volumes')} placeholder={t('data:/var/lib/data')} value={form.volumes} onchange={(v) => { form.volumes = v; }} />
    <TextArea compact label={t('Environment')} placeholder={t('NAME=value')} rows={3} value={env} oninput={(e) => { env = (e.currentTarget as HTMLTextAreaElement).value; }} />
    <Select compact label={t('Restart')} options={RESTART} value={form.restart} onchange={(o) => { if (o) form.restart = o.value; }} />
    <Switch compact label={t('Start It')} checked={form.start} onchange={(v) => { form.start = v; }} />
    <div class="ac-buttons">
        <Button size="sm" variant="ghost" onclick={() => (cv.space.adding = false)}>{t('Cancel')}</Button>
        <Button size="sm" variant="solid" type="submit" icon="lucide:plus" loading={busy} disabled={!form.image.trim()}>{t('Add')}</Button>
    </div>
</form>

<style>

    .ac {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .ac-title { font-weight: var(--font-weight-semibold); }

    .ac-buttons {
        display:         flex;
        justify-content: flex-end;
        gap:             var(--space-xs);
    }

</style>
