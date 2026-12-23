<!-- Which of a repeating event's occurrences a change or a delete is for, as Google Calendar asks
     (docs/communication/calendar.md#events): This Event, This and Following Events, All Events. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import RadioGroup from '#lib/components/RadioGroup.svelte';
    import type { Which } from './calendar.svelte.ts';

    interface Props {
        verb:     'change' | 'delete';
        /** Called once: the answer, or null when cancelled. */
        onanswer: (w: Which | null) => void;
    }

    let { verb, onanswer }: Props = $props();

    let which = $state('this');
    let open = $state(true);
    let answered = false;
    const del = $derived(verb === 'delete');

    function answer(w: Which | null) {
        if (answered) return;
        answered = true;
        onanswer(w);
    }

</script>

<ConfirmDialog
    bind:open
    title={del ? t('Delete a repeating event') : t('Change a repeating event')}
    confirm_label={del ? t('Delete') : t('Change')}
    variant={del ? 'danger' : 'default'}
    onconfirm={() => answer(which as Which)}
    oncancel={() => answer(null)}
    onclose={() => answer(null)}
>
    <RadioGroup
        aria_label={t('Which events')}
        bind:value={which}
        items={[
            { value: 'this', label: t('This event') },
            { value: 'following', label: t('This and following events') },
            { value: 'all', label: t('All events') }
        ]}
    />
</ConfirmDialog>
