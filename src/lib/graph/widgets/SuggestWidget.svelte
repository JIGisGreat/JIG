<!-- A text field that offers suggested values (docs/graph/nodes/input-widgets.md#suggested-values),
     such as installed models. Any text is still accepted: suggestions are a help, not a limit. A
     value that's a suggestion shows its label (a prompt's name, not its key). An image loader's
     File (`uses_default`) says, empty, what it loads, as a model field says its default
     (docs/ai/models/connections.md#the-model-value). -->
<script lang="ts">

    import Autocomplete from '#lib/components/Autocomplete.svelte';
    import { fetchSuggestions, knownSuggestions } from '../suggest.svelte.ts';
    import { knownFiles } from '../models.svelte.ts';
    import { engineText, errorText } from '#lib/app/errors.ts';
    import { locale, t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        value:    string;
        label:    string;
        source:   string;
        onchange: (value: string) => void;
        compact?: boolean;
        /** The image loader's folder whose default an empty value loads. */
        uses_default?: string;
        /** Another input's value the source is given (`suggest_by`, a Profile's Model): its
            list is kept per value. Undefined when it takes none, or that input is linked. */
        by?: string;
        /** What empty says, when it means something (None: the model's own settings). */
        placeholder?: string;
    }

    let { value, label, source, onchange, compact = true, uses_default, by, placeholder }: Props = $props();

    // What empty says when the default image model is for the other loader, by its folder.
    const OTHER: Record<string, () => string> = {
        diffusion_models: () => t('No default: the default image model is a diffusion model'),
        checkpoints: () => t('No default: the default image model is a checkpoint')
    };
    const empty = $derived.by(() => {
        if (!uses_default) return placeholder;
        const used = knownFiles()[uses_default];
        if (used?.file) return t('Default ({model})', { model: used.file });
        return (used?.other && OTHER[used.other]?.()) || t('No default: choose one');
    });

    let opened = $state(false);
    let loading = $state(false);
    let error = $state<string>();

    // Shared by every field using the source; only fetched for a field with a value to name, or
    // once one is opened.
    // A label, detail or heading in the engine's words is translated, a detail as a line starts
    // (an automation's triggers), and a node's name or category as the nodes' text is.
    const options = $derived((value || opened ? knownSuggestions(source, by) : []).map((o) => {
        if (o.node) return { ...o, label: t.node(o.label), detail: o.detail && t.node(o.detail) };
        if (!o.label_said && !o.detail_said && !o.group_said) return o;
        const detail = o.detail_said ? engineText(o.detail ?? '', o.detail_said, t.engine) : o.detail;
        return {
            ...o,
            label: engineText(o.label, o.label_said, t.engine),
            detail: detail && detail.charAt(0).toLocaleUpperCase(locale()) + detail.slice(1),
            group: o.group_said ? engineText(o.group ?? '', o.group_said, t.engine) : o.group
        };
    }));

    // Fetched again each time the list opens: models come and go while the editor is open.
    async function refresh() {
        opened = true;
        loading = true;
        error = errorText(await fetchSuggestions(source, by)) || undefined;
        loading = false;
    }

</script>

<Autocomplete
    {compact}
    toggle
    {label}
    {value}
    {options}
    {loading}
    placeholder={empty}
    message={error}
    empty_label={t('Nothing to suggest')}
    max_suggestions={50}
    {onchange}
    onopen={refresh}
/>
