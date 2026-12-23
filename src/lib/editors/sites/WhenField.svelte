<!-- A post's date and time (docs/editors/sites/list-and-sidebar.md#the-sidebar): a day picked and a
     time typed, in this computer's time zone, given back as an ISO date and time in UTC, or empty.
     Its date and Schedule…'s time. -->
<script lang="ts">

    import DatePicker from '#lib/components/DatePicker.svelte';
    import TimePicker from '#lib/components/TimePicker.svelte';

    interface Props {
        label:    string;
        value:    string;
        onchange: (iso: string) => void;
    }

    let { label, value, onchange }: Props = $props();

    const when = $derived(value ? new Date(value) : undefined);
    const two = (n: number) => String(n).padStart(2, '0');
    const time = $derived(when && !Number.isNaN(when.getTime()) ? `${two(when.getHours())}:${two(when.getMinutes())}` : '');

    function set(day: Date | undefined, at: string) {
        if (!day) return onchange('');
        const [h, m] = (at || '09:00').split(':').map(Number);
        const d = new Date(day);
        d.setHours(h, m, 0, 0);
        onchange(d.toISOString());
    }

</script>

<div class="wf">
    <div class="wf-day"><DatePicker compact {label} value={when} onselect={(d) => set(d, time)} /></div>
    <TimePicker compact icon_only aria_label={label} value={time} onchange={(at) => set(when ?? new Date(), at)} />
</div>

<style>

    .wf {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .wf-day {
        flex:      1;
        min-width: 0;
    }

</style>
