<!-- The Agents editor's Chat section: what a new chat with the agent opens with, the voice its
     replies are read aloud in (docs/editors/chat/composer.md#reading-aloud), tried with its
     greeting, and the picture behind its chats, with its own Dim and Blur. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { readAloud, reading } from '#lib/app/reading.svelte.ts';
    import Select from '#lib/components/Select.svelte';
    import { nodeDef } from '#lib/graph/registry.svelte.ts';
    import PictureFields from '#lib/app/PictureFields.svelte';
    import Button from '#lib/components/Button.svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import { chooseAgentPicture, pictureUrl, setAgentPicture, updateAgent, type AgentInfo } from '#lib/editors/chat/agents.svelte.ts';

    interface Props {
        agent: AgentInfo;
    }

    let { agent }: Props = $props();

    const background = $derived(pictureUrl(agent, 'background'));

    // Speak Text's voices, as its node offers them; Default is Phonon's.
    const DEFAULT_VOICE = 'easton';
    const voices = $derived.by(() => {
        const offered = nodeDef('media.speak_text')?.inputs.find((i) => i.id === 'voice')?.options ?? [];
        const named = offered.find((o) => o.value === DEFAULT_VOICE);
        return [
            { value: '', label: named ? t('Default ({name})', { name: t.node(named.label, undefined, named.context) }) : t('Default') },
            ...offered.map((o) => ({ value: o.value, label: t.node(o.label, undefined, o.context) }))
        ];
    });
    // Tried with its greeting, or its name: Phonon speaks English.
    const trying = $derived(`voice:${agent.id}`);
    const tryVoice = () => void readAloud(trying, agent.greeting.trim() || `Hello, I'm ${agent.name}.`, agent.voice ?? '');

    function setGreeting(e: Event) {
        const greeting = (e.currentTarget as HTMLTextAreaElement).value;
        if (greeting !== agent.greeting) void updateAgent(agent, { greeting }, t('Change Agent'));
    }

</script>

<CollapsibleSection title={t('Chat')} open>
    <div class="ab-section">
        <TextArea label={t('Greeting')} placeholder={t('Opens a new chat')} value={agent.greeting} height="3.5rem" onchange={setGreeting} onkeydown={(e) => e.stopPropagation()} />
        <div class="ab-row ab-row--end">
            <div class="ab-grow">
                <Select label={t('Voice')} options={voices} value={agent.voice ?? ''}
                    onchange={(o) => o && o.value !== (agent.voice ?? '') && void updateAgent(agent, { voice: o.value }, t('Change Agent Voice'))} />
            </div>
            <Button variant="ghost" icon={reading.id === trying ? 'lucide:square' : 'lucide:volume-2'} loading={reading.id === trying && reading.phase === 'starting'}
                tooltip={tip('Hear its greeting in this voice, by Preferences › AI › Default Models › Voice')} onclick={tryVoice}>{reading.id === trying ? t('Stop') : t('Try')}</Button>
        </div>
        <div class="ab-field">
            <div class="ab-label">{t('Background')}</div>
            <div class="ab-row">
                {#if background}
                    <div class="ab-bg" style="background-image: url('{background}');" role="img" aria-label={t('Chat background')}></div>
                {:else}
                    <div class="ab-bg is-empty">{t('None')}</div>
                {/if}
                <div class="ab-col">
                    <Button variant="ghost" icon="lucide:image" onclick={() => chooseAgentPicture(agent, 'background')}>{background ? t('Change') : t('Choose')}</Button>
                    {#if background}
                        <Button variant="ghost" icon="lucide:x" onclick={() => void setAgentPicture(agent, 'background', null)}>{t('Remove')}</Button>
                    {/if}
                </div>
            </div>
            {#if background}
                <!-- Its own, as the area's background has (docs/editors/window/backgrounds.md). -->
                <PictureFields compact={false} dim={agent.background_dim ?? 50} blur={agent.background_blur ?? 0}
                    onchange={(c) => void updateAgent(agent, Object.fromEntries(Object.entries(c).map(([k, v]) => [`background_${k}`, v])), t('Change Chat Background'))} />
            {/if}
        </div>
    </div>
</CollapsibleSection>

<style>

    .ab-section {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        font-size:      var(--font-size-xs);
    }

    .ab-field {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    /* As the fields' own labels. */
    .ab-label {
        font-weight:   var(--font-weight-semibold);
        color:         var(--colour-text-secondary);
        line-height:   var(--font-leading-none);
    }

    .ab-row {
        display:     flex;
        align-items: flex-start;
        gap:         var(--space-xs);
    }

    .ab-row--end { align-items: flex-end; }

    .ab-grow {
        flex:      1;
        min-width: 0;
        max-width: 24rem;
    }

    .ab-col {
        display:        flex;
        flex-direction: column;
        align-items:    flex-start;
    }

    .ab-bg {
        width:               12rem;
        aspect-ratio:        16 / 9;
        border-radius:       var(--radius-md);
        border:              var(--border-width-sm) solid var(--colour-border-default);
        background-size:     cover;
        background-position: center;
    }

    .ab-bg.is-empty {
        display:         flex;
        align-items:     center;
        justify-content: center;
        color:           var(--colour-text-tertiary);
        border-style:    dashed;
    }

</style>
