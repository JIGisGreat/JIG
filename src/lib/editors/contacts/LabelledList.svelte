<!-- A contact's email addresses or phone numbers in the sidebar: each with its label (one JIG
     knows, or the user's own with Custom…), changed in place, removed with ×, and another added
     at the end, saved once it has a value. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { focused, labelOptions, CUSTOM } from './labels.ts';
    import type { Labelled } from './contacts.svelte.ts';

    interface Props {
        kind:     'emails' | 'phones';
        entries:  Labelled[];
        disabled: boolean;
        onchange: (entries: Labelled[]) => void;
    }

    let { kind, entries, disabled, onchange }: Props = $props();

    /** The entry whose own label is being typed, and whether a new one's value is. */
    let custom = $state<number | null>(null);
    let adding = $state(false);

    const value = (e: Event) => (e.currentTarget as HTMLInputElement).value.trim();
    const stop = (e: KeyboardEvent) => {
        e.stopPropagation();
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
    };
    const set = (i: number, part: Partial<Labelled>) => onchange(entries.map((x, n) => (n === i ? { ...x, ...part } : x)));

    function label(i: number, v: string | undefined) {
        if (v === CUSTOM) return void (custom = i);
        if (v && v !== entries[i].label) set(i, { label: v });
    }

</script>

<div class="ll">
    {#each entries as entry, i (i)}
        {@const options = labelOptions(kind, entry.label)}
        <div class="ll-row">
            {#if custom === i}
                <div {@attach focused}><TextField compact aria_label={t('Label')} value={entry.label} onblur={(e) => { custom = null; if (value(e) && value(e) !== entry.label) set(i, { label: value(e) }); }} onkeydown={stop} /></div>
            {:else}
                <Select compact aria_label={t('Label')} {options} value={entry.label} {disabled} onchange={(o) => label(i, o?.value)} />
            {/if}
            <TextField compact aria_label={kind === 'emails' ? t('Email address') : t('Phone number')} value={entry.value} {disabled} dir="ltr"
                onchange={(e) => (value(e) ? value(e) !== entry.value && set(i, { value: value(e) }) : onchange(entries.filter((_, n) => n !== i)))} onkeydown={stop} />
            {#if !disabled}
                <Button size="xs" compact variant="ghost" icon="lucide:x" tooltip={kind === 'emails' ? tip('Remove this email address') : tip('Remove this phone number')}
                    onclick={() => onchange(entries.filter((_, n) => n !== i))} />
            {/if}
        </div>
    {/each}
    {#if adding}
        <div class="ll-new" {@attach focused}>
            <TextField compact dir="ltr" aria_label={kind === 'emails' ? t('New email address') : t('New phone number')}
                onblur={(e) => { adding = false; if (value(e)) onchange([...entries, { value: value(e), label: kind === 'emails' ? 'home' : 'mobile' }]); }} onkeydown={stop} />
        </div>
    {:else if !disabled}
        <div>
            <Button size="xs" compact variant="ghost" icon="lucide:plus" onclick={() => (adding = true)}>{kind === 'emails' ? t('Add Email Address') : t('Add Phone Number')}</Button>
        </div>
    {/if}
</div>

<style>

    .ll { display: flex; flex-direction: column; gap: var(--space-2xs); }

    .ll-row {
        display:               grid;
        grid-template-columns: minmax(0, 2fr) minmax(0, 3fr) auto;
        gap:                   var(--space-2xs);
        align-items:           center;
    }

</style>
