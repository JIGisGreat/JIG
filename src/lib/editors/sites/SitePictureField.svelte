<!-- A site's icon or share picture in its Settings (docs/editors/sites/settings.md): the path
     field with its file dialog, which offers the image resources too (a picked one kept as
     `image:<id>`, shown by its name), and a hint under it. A pick is sent at once; what's typed is
     sent once the field is left or given Enter, so a path half typed isn't refused. -->
<script lang="ts">

    import FieldHint from '#lib/components/FieldHint.svelte';
    import PathWidget from '#lib/graph/widgets/PathWidget.svelte';

    interface Props {
        label:    string;
        value:    string;
        hint:     string;
        onchange: (value: string) => void;
    }

    let { label, value, hint, onchange }: Props = $props();

    let box = $state<HTMLElement>();
    /** What's typed and not yet sent. */
    let draft = $state<string | null>(null);

    function changed(v: string) {
        draft = v;
        // Picked in the dialog: the field doesn't have the caret.
        if (!box?.contains(document.activeElement)) send();
    }

    function send() {
        if (draft === null) return;
        const v = draft.trim();
        draft = null;
        if (v !== value) onchange(v);
    }

    function keys(e: KeyboardEvent) {
        e.stopPropagation();
        if (e.key === 'Enter') send();
    }

</script>

<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
<div class="spf" bind:this={box} onfocusout={send} onkeydown={keys} role="group">
    <PathWidget {label} value={draft ?? value} subtype="file_path" picture="shown" compact={false} onchange={changed} />
    <FieldHint>{hint}</FieldHint>
</div>

<style>

    .spf {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
        min-width:      0;
    }

</style>
