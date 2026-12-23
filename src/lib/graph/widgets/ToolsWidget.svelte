<!-- The widget of a Tools or Skills socket (docs/ai/tools/choosing-tools.md): a button that says
     what's picked, opening the picker in a dialog. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import CompactLabel from '#lib/components/CompactLabel.svelte';
    import Modal from '#lib/components/Modal.svelte';
    import SkillPicker from '#lib/editors/chat/SkillPicker.svelte';
    import ToolPicker from '#lib/editors/chat/ToolPicker.svelte';
    import { skillEntries, toolEntries } from '#lib/editors/chat/agents.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        kind:     'tools' | 'skills';
        label:    string;
        value:    unknown;
        onchange: (value: unknown) => void;
    }

    let { kind, label, value, onchange }: Props = $props();

    let open = $state(false);

    const count = $derived(kind === 'tools' ? toolEntries(value).length : skillEntries(value).length);
    const text = $derived(
        kind === 'tools'
            ? count ? t(['{n} entry', '{n} entries'], { n: count }) : t('No tools')
            : count ? t(['{n} skill', '{n} skills'], { n: count }) : t('No skills')
    );

</script>

<div class="tw">
    <CompactLabel text={label} fill />
    <Button size="xs" compact variant="outline" icon={kind === 'tools' ? 'lucide:wrench' : 'lucide:book-open'}
        tooltip={kind === 'tools' ? tip('Choose tools') : tip('Choose skills')} onclick={() => (open = true)}>{text}</Button>
</div>

{#if open}
    <Modal open title={label} size="md" onclose={() => (open = false)}>
        <div class="tw-body win-chrome">
            {#if kind === 'tools'}
                <ToolPicker value={toolEntries(value)} onchange={(v) => onchange(v)} />
            {:else}
                <SkillPicker value={skillEntries(value)} onchange={(v) => onchange(v)} />
            {/if}
        </div>
    </Modal>
{/if}

<style>

    .tw {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        height:      var(--control-compact-height);
        min-width:   0;
        font-size:   var(--control-compact-font-size);
    }

    .tw-body {
        max-height: 70vh;
        overflow-y: auto;
    }

</style>
