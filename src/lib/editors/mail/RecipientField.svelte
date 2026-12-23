<!-- To, Cc or Bcc while writing (docs/editors/mail.md#writing): addresses and names separated by
     commas, as the engine reads them, with contacts suggested for the one being typed, after the
     last comma. Picking one puts in its name and address. -->
<script lang="ts">

    import SuggestionList, { type SuggestionItem } from '#lib/components/SuggestionList.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { ranked } from '#lib/utils/search.ts';
    import type { Address } from './mail.svelte.ts';
    import { peopleText } from './writing.svelte.ts';

    interface Props {
        label:     string;
        value:     string;
        /** Everyone suggested: contacts' addresses. */
        people:    Address[];
        onchange:  (value: string) => void;
    }

    let { label, value, people, onchange }: Props = $props();

    let open = $state(false);
    let list: SuggestionList | undefined = $state();

    /** The one being typed: after the last comma. */
    const cut = $derived(value.lastIndexOf(',') + 1);
    const typed = $derived(value.slice(cut).trim());
    const items = $derived.by((): SuggestionItem[] => {
        if (!open || typed.length < 1) return [];
        return ranked(people, typed, (p) => [p.name, p.address])
            .slice(0, 8)
            .map((p) => ({ id: p.address, label: p.name || p.address, hint: p.name ? p.address : undefined, icon: 'lucide:user' }));
    });

    function pick(item: SuggestionItem) {
        const p = people.find((x) => x.address === item.id);
        if (!p) return;
        const before = value.slice(0, cut).trimEnd();
        onchange(`${before ? `${before} ` : ''}${peopleText([p])}, `);
        open = false;
    }

    function keydown(e: KeyboardEvent) {
        if (items.length && list?.keydown(e)) return;
        if (e.key === 'Escape') open = false;
    }

</script>

<div class="rf">
    <TextField compact {label} {value} autocomplete="off"
        oninput={(e) => { onchange((e.currentTarget as HTMLInputElement).value); open = true; }}
        onblur={() => (open = false)}
        onkeydown={keydown} />
    {#if items.length}
        <div class="rf-list">
            <SuggestionList bind:this={list} compact title={t('Contacts')} {items} onpick={pick} onclose={() => (open = false)} />
        </div>
    {/if}
</div>

<style>

    .rf { position: relative; }

    .rf-list {
        position: absolute;
        top:      100%;
        inset-inline-start:     0;
        inset-inline-end:    0;
        z-index:  var(--z-dropdown);
    }

</style>
