<!-- A Form Submitted trigger's fields (docs/library/sites/forms.md#forms): the sites whose pages'
     Forms it takes (any when none are chosen), and text the form's name holds. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    import MultiSelect from '#lib/components/MultiSelect.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { engineCall } from '#lib/app/engine.svelte.ts';
    import type { Trigger, TriggerInfo } from './automations.svelte.ts';

    interface Props {
        trigger:  TriggerInfo;
        onchange: (changes: Partial<Trigger>) => void;
    }

    let { trigger: tr, onchange }: Props = $props();

    // The sites to choose from, read once each time it's shown.
    let sites = $state<{ id: string; name: string }[]>([]);
    $effect(() => {
        void engineCall<{ sites: { id: string; name: string }[] }>('GET', '/api/sites').then((got) => (sites = got?.sites ?? []));
    });

    const options = $derived(sites.map((s) => ({ value: s.id, label: s.name })));

    const text = (e: Event) => (e.currentTarget as HTMLInputElement).value;
    const stop = (e: KeyboardEvent) => {
        e.stopPropagation();
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
    };

</script>

<MultiSelect compact label={t('Sites')} placeholder={t('Any')} {options} value={tr.sites ?? []} onchange={(v) => onchange({ sites: v })} />
<TextField
    compact
    label={t('Form')}
    placeholder={t('Any')}
    helper={tip('Text the Form’s name holds; any when empty')}
    value={tr.match ?? ''}
    onchange={(e) => onchange({ match: text(e).trim() })}
    onkeydown={stop}
/>
<div class="ft-note">{t('Each submission a visitor sends runs it once, with what they sent as its Fields.')}</div>

<style>

    .ft-note { color: var(--colour-text-tertiary); }

</style>
