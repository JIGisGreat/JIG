<!-- The user's notes on a model, in its details in Preferences › AI › Models
     (docs/ai/models/model-store.md#notes), kept with its record of where it came from when the
     field loses focus. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import TextArea from '#lib/components/TextArea.svelte';
    import { setModelNotes } from './store.svelte.ts';

    interface Props {
        /** The model's name, or an image model file's folder and file. */
        name:  string;
        notes: string;
    }

    let { name, notes }: Props = $props();

    function keep(e: FocusEvent) {
        const value = (e.currentTarget as HTMLTextAreaElement).value;
        if (value.trim() !== notes) void setModelNotes(name, value);
    }

</script>

<TextArea
    label={t('Notes')}
    placeholder={t("Your own: what it's good at, the settings that suit it, what to try next")}
    value={notes}
    height="4rem"
    max_height="16rem"
    onblur={keep}
/>
