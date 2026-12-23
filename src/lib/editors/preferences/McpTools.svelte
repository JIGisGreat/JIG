<!-- A tested MCP server's tools (docs/ai/mcp/servers.md#read-only-tools), each with what its server says
     of it (shown, never trusted) and a Read Only switch: a tool is a side effect, asked about
     before an agent uses it, until the user says it changes nothing. A long list is searched,
     and drawn only where it's in view (VirtualList, from 150). -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import Badge from '#lib/components/Badge.svelte';
    import SearchInput from '#lib/components/SearchInput.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import VirtualList from '#lib/components/VirtualList.svelte';
    import { matches } from '#lib/utils/search.ts';
    import type { McpTool } from './mcp.svelte.ts';

    interface Props {
        tools:    McpTool[];
        /** The names marked Read Only, the server's own list. */
        read_only: string[];
        onchange: (read_only: string[]) => void;
    }

    let { tools, read_only, onchange }: Props = $props();

    let query = $state('');
    const shown = $derived(query.trim() ? tools.filter((x) => matches(query, x.name, x.title, x.description)) : tools);
    const marked = $derived(new Set(read_only));

    function mark(name: string, on: boolean) {
        onchange(on ? [...read_only, name] : read_only.filter((n) => n !== name));
    }

    // What its server says of it: a hint, never taken as so.
    function hint(x: McpTool): { text: string; colour: 'neutral' | 'warning' } | null {
        if (x.hints.read_only) return { text: t('Says it changes nothing'), colour: 'neutral' };
        if (x.hints.destructive) return { text: t('Says it may delete'), colour: 'warning' };
        return null;
    }

</script>

{#snippet row(x: McpTool)}
    {@const said = hint(x)}
    <div class="mt-row" role="group" aria-label={x.name}>
        <div class="mt-text">
            <div class="mt-name"><span translate="no">{x.title || x.name}</span>{#if said}<Badge text={said.text} colour={said.colour} />{/if}</div>
            {#if x.description}<div class="mt-description" translate="no">{x.description}</div>{/if}
        </div>
        <Switch label={t('Read Only')} checked={marked.has(x.name)} onchange={(v) => mark(x.name, v)} />
    </div>
{/snippet}

<div class="mt">
    {#if tools.length > 8}
        <SearchInput compact fill placeholder={t('Search tools')} aria_label={t('Search tools')} bind:value={query} />
    {/if}
    <div class="mt-list">
        <VirtualList items={shown} key={(x: McpTool) => x.name}>
            {#snippet children(x: McpTool)}{@render row(x)}{/snippet}
        </VirtualList>
    </div>
</div>

<style>

    .mt {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .mt-list {
        max-block-size: 24rem;
        overflow-y:     auto;
    }

    .mt-row {
        display:       flex;
        align-items:   center;
        gap:           var(--space-sm);
        padding-block: var(--space-xs);
        border-block-end: var(--border-width-sm) solid var(--colour-border-default);
    }

    .mt-text {
        flex:      1;
        min-width: 0;
    }

    .mt-name {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        font-family: var(--font-family-mono, monospace);
        color:       var(--colour-text-primary);
    }

    .mt-description {
        color:         var(--colour-text-secondary);
        font-size:     var(--font-size-sm);
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

</style>
