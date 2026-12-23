<!-- An agent's avatar: its picture, or its icon in its colour, with a green dot while its model is
     loaded and ready, by JIG or a provider that loads its own (as Open WebUI shows it; nothing when it isn't). -->
<script lang="ts">

    import { tip } from '#lib/i18n/i18n.svelte.ts';
    import Avatar from '#lib/components/Avatar.svelte';
    import { pictureUrl, type AgentInfo } from '#lib/editors/chat/agents.svelte.ts';
    import { loadedModel } from './models.svelte.ts';
    import { iconColour } from '#lib/app/appearance.svelte.ts';

    interface Props {
        agent: AgentInfo;
        size?: string;
        /** Show the loaded dot. */
        dot?:  boolean;
    }

    let { agent, size = '2rem', dot = true }: Props = $props();

    const picture = $derived(pictureUrl(agent, 'avatar'));
    const loaded = $derived(dot && !!loadedModel(agent.values.agent_model as string | undefined));

</script>

<div class="aa" data-tooltip={loaded ? tip('{model} is loaded', { model: agent.values.agent_model }) : undefined}>
    <Avatar
        display={picture ? 'picture' : 'icon'}
        profile_picture={picture}
        icon={agent.icon || 'lucide:bot'}
        icon_colour={iconColour(agent.icon_colour, 'var(--colour-primary-subtle)')}
        {size}
        badge={loaded ? 'status' : undefined}
        badge_status="success"
    />
</div>

<style>

    .aa {
        display:     inline-flex;
        flex-shrink: 0;
    }

    /* Quieter than the design system's profile avatar: a list has many. */
    .aa :global(.avatar) {
        border-width: var(--border-width-sm);
        border-color: var(--colour-border-default);
        background:   color-mix(in srgb, var(--colour-primary) 60%, var(--colour-text-primary));
    }

</style>
