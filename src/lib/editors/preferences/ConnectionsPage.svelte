<!-- Preferences › Connections: JIG's connections to other services, a tab each: the accounts it
     reaches calendars, contacts and mail through (AccountsSection), and MCP, the servers agents
     reach tools through (McpServersSection) and JIG as a server itself (McpServerSection), and
     SSH Keys, the keys JIG keeps and lends (SshKeysSection), the hosts it trusts
     (KnownHostsSection), their nicknames (HostNicknamesSection) and the keys whose packages it trusts (TrustedSignersSection). The
     model providers models are reached through are AI's, and a line here says so. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import AccountsSection from './AccountsSection.svelte';
    import HostNicknamesSection from './HostNicknamesSection.svelte';
    import KnownHostsSection from './KnownHostsSection.svelte';
    import McpServerSection from './McpServerSection.svelte';
    import McpServersSection from './McpServersSection.svelte';
    import PrefTab from './PrefTab.svelte';
    import SshKeysSection from './SshKeysSection.svelte';
    import TrustedSignersSection from './TrustedSignersSection.svelte';
    import { usePanels } from './PrefSection.svelte';

    const panels = usePanels();

</script>

<div class="cp-line">
    {#each t.parts('The model providers models are reached through are under {where}.', { where: t('AI › Model Providers') }) as part, i (i)}{#if typeof part === 'string'}{part}{:else}<button type="button" class="cp-link" onclick={() => panels?.go('ai/model-providers')}>{part.value}</button>{/if}{/each}
</div>

<PrefTab id="accounts"><AccountsSection /></PrefTab>
<PrefTab id="mcp">
    <McpServersSection />
    <McpServerSection />
</PrefTab>
<PrefTab id="ssh-keys">
    <SshKeysSection />
    <KnownHostsSection />
    <HostNicknamesSection />
    <TrustedSignersSection />
</PrefTab>

<style>

    .cp-line {
        max-width:   52rem;
        color:       var(--colour-text-tertiary);
        line-height: var(--font-leading-relaxed);
    }

    .cp-link {
        all:             unset;
        color:           var(--colour-text-link);
        text-decoration: underline;
        cursor:          pointer;
    }

    .cp-link:hover         { color: var(--colour-text-link-hover); }
    .cp-link:focus-visible { box-shadow: var(--shadow-focus-ring); }

</style>
