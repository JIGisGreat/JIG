<!-- An agent's Profile (docs/ai/models/nodes.md#model-profiles): None, or one of the model profiles
     for its model, as the engine matches them, so it's picked without editing its behaviour. One
     that's gone, or isn't for its model now, is named as such and runs without it. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Select from '#lib/components/Select.svelte';
    import { knownProfiles, profilesFor } from '#lib/editors/preferences/model-profiles.svelte.ts';

    interface Props {
        /** Its model value; empty for the default chat model. */
        model:    string;
        value:    string;
        onchange: (value: string) => void;
    }

    let { model, value, onchange }: Props = $props();

    const options = $derived.by(() => {
        const found = (profilesFor(model) ?? []).map((p) => ({ value: p.id, label: p.name, description: p.description || undefined }));
        if (value && !found.some((o) => o.value === value)) {
            const p = knownProfiles().find((x) => x.id === value);
            found.unshift(p
                ? { value, label: t('{name} (not for this model)', { name: p.name }), description: tip('Not used: its model’s own settings are') }
                : { value, label: t('A profile that’s gone'), description: tip('Not used: its model’s own settings are') });
        }
        return [{ value: '', label: t('None'), description: tip('The model’s own settings') }, ...found];
    });

</script>

<div data-tooltip={tip('Options kept for the model and a use, in Preferences › AI › Model Profiles. Temperature and Context Length set here win over its own.')}>
    <Select label={t('Profile')} {value} {options} onchange={(o) => o && o.value !== value && onchange(o.value)} />
</div>
