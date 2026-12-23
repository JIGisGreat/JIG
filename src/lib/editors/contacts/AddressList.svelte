<!-- A contact's postal addresses in the sidebar: each with its label and its parts (street, city,
     region, postal code, country), changed in place, removed with ×, and another added. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { focused, labelOptions, CUSTOM } from './labels.ts';
    import type { PostalAddress } from './contacts.svelte.ts';

    interface Props {
        entries:  PostalAddress[];
        disabled: boolean;
        onchange: (entries: PostalAddress[]) => void;
    }

    let { entries, disabled, onchange }: Props = $props();

    const PARTS = ['street', 'city', 'region', 'postcode', 'country'] as const;
    const names: Record<(typeof PARTS)[number], () => string> = {
        street: () => t('Street'),
        city: () => t('City'),
        region: () => t('Province or State'),
        postcode: () => t('Postal Code'),
        country: () => t('Country')
    };

    /** The address whose own label is being typed, and a new one being filled in. */
    let custom = $state<number | null>(null);
    let fresh = $state<PostalAddress | null>(null);

    const value = (e: Event) => (e.currentTarget as HTMLInputElement).value.trim();
    const stop = (e: KeyboardEvent) => {
        e.stopPropagation();
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
    };
    const set = (i: number, part: Partial<PostalAddress>) => onchange(entries.map((x, n) => (n === i ? { ...x, ...part } : x)));

    function label(i: number, v: string | undefined) {
        if (v === CUSTOM) return void (custom = i);
        if (v && v !== entries[i].label) set(i, { label: v });
    }

    /** A new address is saved once one of its parts has something in it. */
    function fill(part: (typeof PARTS)[number], v: string) {
        if (!fresh || !v) return;
        onchange([...entries, { ...fresh, [part]: v }]);
        fresh = null;
    }

</script>

<div class="al">
    {#each entries as entry, i (i)}
        <div class="al-entry">
            <div class="al-head">
                {#if custom === i}
                    <div class="al-grow" {@attach focused}><TextField compact aria_label={t('Label')} value={entry.label} onblur={(e) => { custom = null; if (value(e) && value(e) !== entry.label) set(i, { label: value(e) }); }} onkeydown={stop} /></div>
                {:else}
                    <div class="al-grow"><Select compact aria_label={t('Label')} options={labelOptions('addresses', entry.label)} value={entry.label} {disabled} onchange={(o) => label(i, o?.value)} /></div>
                {/if}
                {#if !disabled}
                    <Button size="xs" compact variant="ghost" icon="lucide:x" tooltip={tip('Remove this address')} onclick={() => onchange(entries.filter((_, n) => n !== i))} />
                {/if}
            </div>
            {#each PARTS as part (part)}
                <TextField compact label={names[part]()} value={entry[part]} {disabled} onchange={(e) => value(e) !== entry[part] && set(i, { [part]: value(e) })} onkeydown={stop} />
            {/each}
        </div>
    {/each}
    {#if fresh}
        <div class="al-entry" {@attach focused}>
            {#each PARTS as part (part)}
                <TextField compact label={names[part]()} value="" onchange={(e) => fill(part, value(e))} onkeydown={(e) => { stop(e); if (e.key === 'Escape') fresh = null; }} />
            {/each}
        </div>
    {:else if !disabled}
        <div>
            <Button size="xs" compact variant="ghost" icon="lucide:plus" onclick={() => (fresh = { street: '', city: '', region: '', postcode: '', country: '', label: 'home' })}>{t('Add Address')}</Button>
        </div>
    {/if}
</div>

<style>

    .al { display: flex; flex-direction: column; gap: var(--space-xs); }
    .al-entry { display: flex; flex-direction: column; gap: var(--space-2xs); }
    .al-head { display: flex; align-items: center; gap: var(--space-2xs); }
    .al-grow { flex: 1; min-width: 0; }

</style>
