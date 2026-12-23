<!-- A tool call waiting for the user (docs/ai/tools/approving.md): the tool, what it
     changes or would read (#asking-before-reading), and its inputs, each whole and scrolling when
     long, bidirectional controls shown rather than obeyed; what the chat has read from outside,
     which makes it ask whatever its setting, and a place it hasn't sent to
     (docs/architecture/safeguards/untrusted-content.md); with Allow Once, Allow for This Chat,
     Always Allow (this agent never asks about this tool again) and Deny, and when it's denied if
     nobody answers. A run paused at a limit on what goes out has Go On and Stop instead, and an
     agent's mail to many only Allow Once and Deny
     (docs/architecture/safeguards/what-goes-out.md). A picture that may show a real person,
     kept in what's made, asks whether they agreed, with the picture and Go On and Stop
     (docs/architecture/safeguards/generated-media.md#consent). Above the chat's composer, and
     in the window's Notifications and the queue pop-over. -->
<script lang="ts">

    import BidiText from '#lib/components/BidiText.svelte';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import { relative } from '#lib/app/when.ts';
    import ValueView from '#lib/graph/ValueView.svelte';
    import { thumbUrl } from '#lib/graph/images.svelte.ts';
    import { answer, approvalWorkflow, type Answer, type ApprovalInfo, type LimitMet, type ReadOutside } from './chats.svelte.ts';
    import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { toolLabel } from './tool-label.ts';

    interface Props {
        approval: ApprovalInfo;
        /** Say whose question it is (outside its chat). */
        source?:  boolean;
        /** Offers to go to where it's asked: its chat, or the workflow whose run asks. */
        ongo?:    () => void;
    }

    let { approval: a, source = false, ongo }: Props = $props();

    let busy = $state(false);

    async function reply(how: Answer) {
        busy = true;
        await answer(a, how);
        busy = false;
    }

    const who = $derived(a.agent?.name ?? t('An agent'));
    const tool = $derived(toolLabel(a.tool));
    // Models often send every argument, empty ones too: those say nothing.
    const given = $derived(Object.entries(a.arguments).filter(([, v]) => v !== '' && v !== null && v !== undefined && !(Array.isArray(v) && !v.length)));
    const expires = $derived(Date.parse(a.expires) / 1000);
    const go_label = $derived(a.chat ? t('Go to Chat') : approvalWorkflow(a) ? t('Show Workflow') : null);
    /** One thing read from outside, in words, its values to be drawn as the user's. */
    function readParts(r: ReadOutside) {
        switch (r.kind) {
            case 'page':   return t.parts('The web page {url}', { url: r.url });
            case 'search': return t.parts('A web search for {query}', { query: r.query });
            case 'mail':   return t.parts('Mail from {from}: {subject}', { from: r.from, subject: r.subject });
            case 'mails':  return t.parts(['A list of {n} message', 'A list of {n} messages'], { n: Number(r.count) });
            case 'form':   return t.parts('A visitor\'s answers to the form {form}', { form: r.form });
            case 'mcp':    return t.parts('A result from {server}\'s {tool}', { server: r.server, tool: r.tool });
            case 'event':  return t.parts('The event {title}, from outside', { title: r.title });
            case 'events': return t.parts(['{n} event from outside', '{n} events from outside'], { n: Number(r.count) });
            case 'contact': return t.parts('The synced contact {name}', { name: r.name });
            case 'contacts': return t.parts(['{n} synced contact', '{n} synced contacts'], { n: Number(r.count) });
            case 'task':   return t.parts('The synced task {title}', { title: r.title });
            case 'submissions': return t.parts('Visitors\' answers to the forms of {site}', { site: r.site });
            case 'program': return t.parts('What {program} printed', { program: r.program });
            case 'container': return t.parts('The container {container}\'s output', { container: r.container });
            case 'git':    return t.parts('What the Git remote {remote} sent', { remote: r.remote });
            case 'mcp_tools': return t.parts('The descriptions of {server}\'s tools', { server: r.server });
            case 'activity': return t.parts('Activity records of runs that may have read from outside');
            case 'notice': return t.parts('A notification from {from} that read from outside: {title}', { from: r.from, title: r.title });
            case 'file':
                if (r.url) return t.parts('The file {path}, downloaded from {url}', { path: r.path, url: r.url });
                if (r.from) return t.parts('The file {path}, from mail from {from}', { path: r.path, from: r.from });
                return t.parts('The file {path}, from outside the files folder', { path: r.path });
        }
    }

    /** What a call would read that it asks about first, in words. */
    function reachParts(r: NonNullable<ApprovalInfo['reaches']>[number]) {
        switch (r.kind) {
            case 'path':    return t.parts('Reads {path}, outside the files folder', { path: r.path });
            case 'secret':  return t.parts('Gives the model the secret variable {name}', { name: r.name });
            case 'address': return r.where === 'machine'
                ? t.parts('Reads {url}, on this machine', { url: r.url })
                : t.parts('Reads {url}, on your local network', { url: r.url });
        }
    }

    /** A line's parts as plain text, for its tooltip when it's cut short. */
    function whole(parts: ReturnType<typeof readParts>): string {
        return parts.map((p) => (typeof p === 'string' ? p : String(p.value))).join('');
    }

    function sendParts(p: NonNullable<ApprovalInfo['sends']>[number]) {
        return p.kind === 'address'
            ? t.parts('Sends to {place}, an address it hasn\'t sent to before', { place: p.address })
            : t.parts('Sends to {place}, a site it hasn\'t sent to before', { place: p.host });
    }

    /** A limit it would pass, in words. */
    function limitParts(l: LimitMet) {
        const n = Number(l.count);
        if (l.within === 'hour' && l.kind === 'refusals') {
            return t.parts(['{host} refused {n} request in the last hour', '{host} refused {n} requests in the last hour'], { host: l.host, n });
        }
        if (l.within === 'hour' && l.kind === 'hosts') {
            return t.parts(['Runs would reach more than {n} site in an hour', 'Runs would reach more than {n} sites in an hour'], { n: n - 1 });
        }
        switch (l.kind) {
            case 'refusals':   return t.parts(['{host} refused {n} request in this run', '{host} refused {n} requests in this run'], { host: l.host, n });
            case 'hosts':      return t.parts(['This run would reach more than {n} site', 'This run would reach more than {n} sites'], { n: n - 1 });
            case 'failures':   return t.parts(['{n} connection failed within a minute', '{n} connections failed within a minute'], { n });
            case 'recipients': return t.parts(['Sends one message to {n} recipient', 'Sends one message to {n} recipients'], { n });
        }
    }

    // A run paused at a limit, or to ask about a person in a picture, rather than a tool call.
    const consent = $derived(a.tool.kind === 'consent' && a.consent ? a.consent : null);
    const paused = $derived(a.tool.kind === 'limit' || !!consent);

    /** What's asked, and outside its chat where. */
    const asks = $derived.by(() => {
        if (consent) return t.parts('{tool} uses a picture that may show a real person', { tool });
        if (paused) return t.parts('{tool} paused its run at a limit on what goes out', { tool });
        const values = { agent: who, tool };
        if (a.source.kind === 'mcp') return t.parts('{client} wants to use {tool} through MCP', { client: a.source.client ?? '', tool });
        if (source && a.chat) return t.parts('{agent} wants to use {tool} in a chat', values);
        if (source && a.source.kind === 'automation') return t.parts('{agent} wants to use {tool} for “{name}”', { ...values, name: a.source.name });
        if (source && a.source.kind === 'task') return t.parts('{agent} wants to use {tool} for the task “{name}”', { ...values, name: a.source.title });
        return t.parts('{agent} wants to use {tool}', values);
    });

</script>

<div class="ac win-chrome" role="group" aria-label={consent ? t('Consent for a picture') : paused ? t('A paused run') : t('Approve a tool call')}>
    <div class="ac-head">
        <Icon icon="lucide:shield-question" size="1rem" colour="var(--colour-feedback-warning)" />
        <div class="ac-title">
            {#each asks as part, i (i)}{#if typeof part === 'string'}{part}{:else if part.name === 'tool'}<strong>{part.value}</strong>{:else}{part.value}{/if}{/each}
        </div>
    </div>
    {#if a.tool.side_effects.length}
        <div class="ac-effects">{a.tool.side_effects.map((e) => t.node(e)).join(' · ')}</div>
    {/if}
    {#each a.reaches ?? [] as r, i (i)}
        <!-- What it would read: outside the files folder, a secret it would be given, or an
             address on this machine or the local network. -->
        <div class="ac-effects">
            {#each reachParts(r) as part, j (j)}{#if typeof part === 'string'}{part}{:else}<strong translate="no"><BidiText text={String(part.value)} /></strong>{/if}{/each}
        </div>
    {/each}
    {#if a.limit}
        <!-- The limit it would pass: Go On lets this run alone past it, until twice as many. -->
        {@const parts = limitParts(a.limit)}
        <div class="ac-effects ac-line" data-tooltip={whole(parts)}>
            {#each parts as part, j (j)}{#if typeof part === 'string'}{part}{:else}<strong translate="no"><BidiText text={String(part.value)} /></strong>{/if}{/each}
        </div>
    {/if}
    {#if consent}
        <!-- The picture, and what it's used for: the video keeps who's in it. -->
        <div class="ac-consent">
            {#if consent.picture.startsWith('image:')}
                <img class="ac-picture" src={thumbUrl(consent.picture, 128)} alt={t('The picture')} />
            {/if}
            <div class="ac-effects">
                {consent.use === 'reference'
                    ? t('The video takes its look from this picture, and keeps who is in it.')
                    : t('The video starts from this picture, and moves who is in it.')}
                {t('If it shows a real person, go on only if they agreed to be in it.')}
            </div>
        </div>
    {/if}
    {#each a.sends ?? [] as p, i (i)}
        <!-- A place it hasn't sent to: asked whatever the tool's setting. Cut short, whole in its
             tooltip. -->
        {@const parts = sendParts(p)}
        <div class="ac-effects ac-line" data-tooltip={whole(parts)}>
            {#each parts as part, j (j)}{#if typeof part === 'string'}{part}{:else}<strong translate="no"><BidiText text={String(part.value)} /></strong>{/if}{/each}
        </div>
    {/each}
    {#if a.read?.length}
        <!-- What was read from outside, which may have prompted the call. -->
        <div class="ac-read">
            <div>{t('It has read this from outside JIG, which may have asked for this call:')}</div>
            <div class="ac-read-list">
                {#each a.read as r, i (i)}
                    {@const parts = readParts(r)}
                    <div class="ac-line" data-tooltip={whole(parts)}>{#each parts as part, j (j)}{#if typeof part === 'string'}{part}{:else}<strong translate="no"><BidiText text={String(part.value)} /></strong>{/if}{/each}</div>
                {/each}
            </div>
        </div>
    {/if}
    {#if given.length}
        <div class="ac-values">
            {#each given as [k, v] (k)}
                <div class="ac-name"><BidiText text={k} /></div>
                <div class="ac-value"><ValueView value={v} /></div>
            {/each}
        </div>
    {/if}
    <div class="ac-actions">
        {#if consent}
            <Button size="xs" compact variant="solid" icon="lucide:check" disabled={busy} tooltip={tip('Anyone real in it agreed: this picture is used, and not asked about again while JIG runs')} onclick={() => reply('once')}>{t('Go On')}</Button>
            <Button size="xs" compact variant="ghost" icon="lucide:square" disabled={busy} tooltip={tip('The node fails, and nothing is made from the picture')} onclick={() => reply('deny')}>{t('Stop')}</Button>
            <div class="ac-expires" data-tooltip={new Date(expires * 1000).toLocaleString(locale())}>{t('Stopped {when} if not answered', { when: relative(expires) })}</div>
        {:else if paused}
            <Button size="xs" compact variant="solid" icon="lucide:play" disabled={busy} tooltip={tip('This run alone carries on, and asks again at twice as many')} onclick={() => reply('once')}>{t('Go On')}</Button>
            <Button size="xs" compact variant="ghost" icon="lucide:square" disabled={busy} tooltip={tip('Every request this run makes from now on fails')} onclick={() => reply('deny')}>{t('Stop')}</Button>
            <div class="ac-expires" data-tooltip={new Date(expires * 1000).toLocaleString(locale())}>{t('Stopped {when} if not answered', { when: relative(expires) })}</div>
        {:else}
            <Button size="xs" compact variant="solid" icon="lucide:check" disabled={busy} onclick={() => reply('once')}>{t('Allow Once')}</Button>
            {#if a.chat && !a.limit}
                <Button size="xs" compact variant="outline" disabled={busy} tooltip={a.read?.length ? tip('Lasts until the chat reads something new from outside JIG') : tip("Don't ask again in this chat while JIG runs")} onclick={() => reply('chat')}>{t('Allow for This Chat')}</Button>
            {/if}
            {#if a.can_always}
                <Button size="xs" compact variant="outline" disabled={busy} tooltip={tip("{agent} won't ask about {tool} again: its setting becomes Never Ask", { agent: who, tool })} onclick={() => reply('always')}>{t('Always Allow')}</Button>
            {/if}
            <Button size="xs" compact variant="ghost" icon="lucide:x" disabled={busy} tooltip={tip('The model is told you refused, and carries on without it')} onclick={() => reply('deny')}>{t('Deny')}</Button>
            <div class="ac-expires" data-tooltip={new Date(expires * 1000).toLocaleString(locale())}>{t('Denied {when} if not answered', { when: relative(expires) })}</div>
        {/if}
        {#if ongo && go_label}
            <Button size="xs" compact variant="ghost" icon={a.chat ? 'lucide:message-square' : 'lucide:workflow'} onclick={ongo}>{go_label}</Button>
        {/if}
    </div>
</div>

<style>

    .ac {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        padding:        var(--space-sm);
        border:         var(--border-width-sm) solid color-mix(in srgb, var(--colour-feedback-warning) 55%, transparent);
        border-radius:  var(--radius-md);
        background:     color-mix(in srgb, var(--colour-feedback-warning) 8%, var(--colour-bg-surface));
        font-size:      var(--font-size-xs);
    }

    .ac-head {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
    }

    .ac-title { min-width: 0; color: var(--colour-text-primary); }

    .ac-consent {
        display:     flex;
        align-items: flex-start;
        gap:         var(--space-sm);
    }

    .ac-picture {
        width:         var(--size-3xl);
        height:        var(--size-3xl);
        object-fit:    cover;
        border-radius: var(--radius-sm);
        flex:          none;
    }
    .ac-effects { color: var(--colour-text-secondary); }
    .ac-read { color: var(--colour-text-secondary); }

    /* A long address or title is cut short: its tooltip has it whole. */
    .ac-line {
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .ac-read-list {
        padding-inline-start: var(--space-sm);
        max-height:           6rem;
        overflow:             auto;
    }

    .ac-values {
        display:               grid;
        grid-template-columns: auto 1fr;
        gap:                   var(--space-3xs) var(--space-sm);
    }

    .ac-name  { color: var(--colour-text-secondary); }
    .ac-value { min-width: 0; max-height: 10rem; overflow: auto; }

    .ac-actions {
        display:     flex;
        flex-wrap:   wrap;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .ac-expires {
        margin-inline-start: auto;
        color:       var(--colour-text-tertiary);
    }

</style>
