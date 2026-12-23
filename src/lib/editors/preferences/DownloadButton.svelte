<!-- A button in Add Model that downloads (Download, Update, Add Vision, Download and Convert), which
     becomes the download's progress once pressed, so it's seen where it was asked for, whatever
     the models' grid shows (docs/ai/models/model-store.md); Go On where it stopped, and Added
     once it's done. `name` is the download's, which is the model's or file's it makes. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { errorText } from '#lib/app/errors.ts';
    import Button from '#lib/components/Button.svelte';
    import { going } from './model-words.ts';
    import { inStore, resumeDownload, store } from './store.svelte.ts';

    interface Props {
        name:     string;
        label:    string;
        icon:     string;
        tooltip?: string;
        /** Had already, with nothing newer to download. */
        added?:   boolean;
        /** Going already when it was listed. */
        downloading?: boolean;
        /** Starts it: whether it was started. */
        onstart:  () => Promise<boolean>;
    }

    let { name, label, icon, tooltip, added = false, downloading = false, onstart }: Props = $props();

    let asking = $state(false);
    let started = $state(false);

    const d = $derived(store.downloads.find((x) => x.name === name));
    const g = $derived(d ? going(d) : null);

    async function press() {
        asking = true;
        started = await onstart();
        asking = false;
    }

</script>

{#if d && g && d.running}
    <Button size="sm" variant="outline" {icon} progress={g.value} tooltip={g.label}>{g.short}</Button>
{:else if d && g}
    <Button size="sm" variant="outline" icon="lucide:play" progress={g.value}
        tooltip={d.error ? errorText(d) : tip('Stopped at {n}%: go on from there', { n: g.value })}
        onclick={() => resumeDownload(d.name)}>{t('Go On')}</Button>
{:else if added || ((started || downloading) && inStore(name))}
    <span class="ms-part">{t('Added')}</span>
{:else}
    <Button size="sm" variant="outline" {icon} {tooltip} loading={asking} onclick={press}>{label}</Button>
{/if}
