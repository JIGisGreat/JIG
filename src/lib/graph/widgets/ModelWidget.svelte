<!-- A model field (docs/ai/models/connections.md#the-model-value): every connection's models of its
     kind, under each connection's name, picked as `connection:name`. Empty, it says which default
     it uses. Any text is still accepted, such as a bare name, which whichever connection has it
     serves. -->
<script lang="ts">

    import Autocomplete from '#lib/components/Autocomplete.svelte';
    import { fetchModels, knownModels, knownUses, modelName, modelOptions, type FilesNode } from '../models.svelte.ts';
    import { nodeDef, registry } from '../registry.svelte.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        value:    string;
        label:    string;
        /** The kind of model it offers; empty for every kind. */
        kind?:    string;
        onchange: (value: string) => void;
        compact?: boolean;
        /** Its own words for being empty, instead of the default it uses (Preferences' defaults). */
        placeholder?: string;
        /** Swaps its node for another type, offered where models are files (JIG's image models)
            that the node the engine places one as reads
            (docs/ai/models/connections.md#the-model-value). */
        onswap?:  (type: string) => void;
    }

    let { value, label, kind = '', onchange, compact = true, placeholder, onswap }: Props = $props();

    let opened = $state(false);
    let loading = $state(false);
    let error = $state<string>();

    // Shared by every field of the kind; only fetched for a field with a value to name, or once
    // one is opened.
    const groups = $derived(value || opened ? knownModels(kind) : []);
    const files = $derived.by((): FilesNode | undefined => {
        const place = registry.places.image_model?.node;
        const def = place ? nodeDef(place) : undefined;
        if (!def) return undefined;
        return { label: t.node(def.label, undefined, def.label_context), ...(onswap ? { swap: () => onswap(def.id) } : {}) };
    });
    const options = $derived(modelOptions(groups, kind, files));
    const fallback = $derived(kind ? (knownUses()[kind] ?? '') : '');
    const empty = $derived(
        placeholder ?? (fallback ? t('Default ({model})', { model: modelName(fallback, knownModels(kind)) }) : t('No default: choose one'))
    );

    // Asked afresh each time the list opens: models come and go while the editor is open.
    async function refresh() {
        opened = true;
        loading = !groups.length;
        error = await fetchModels(kind, true);
        loading = false;
    }

</script>

<Autocomplete
    {compact}
    toggle
    click_opens
    {label}
    {value}
    {options}
    {loading}
    placeholder={empty}
    message={error}
    empty_label={t('No models yet: add one in Preferences › AI › Add Model')}
    max_suggestions={200}
    {onchange}
    onopen={refresh}
/>
