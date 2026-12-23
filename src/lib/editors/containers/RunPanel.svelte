<!-- The Containers sidebar's Run tab (docs/editors/containers/logs-and-console.md#the-run-tab): a
     command run in the container selected through Run in Container's operation, as the node runs
     it, and its runs, newest first, shown as a chat's tool calls are (`Timeline`): what ran, when,
     its exit code and how long it took, and its output as it comes, with Stop while it runs.
     They're kept until the page reloads. Without a shell, Shell is off and the command runs
     directly. -->
<script lang="ts">

    import { duration } from '#lib/app/when.ts';
    import { report } from '#lib/app/engine.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import Timeline, { type TimelineItem } from '#lib/components/Timeline.svelte';
    import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { copyText } from '#lib/utils/clipboard.ts';
    import { clockTime } from '../info/clock.ts';
    import { runs, startRun, stopRun, type ContainerRun } from './container-runs.svelte.ts';
    import type { Container } from './containers.svelte.ts';
    import RunOutput from './RunOutput.svelte';
    import { onMount } from 'svelte';
    import { environment, loadEnvironment } from '../preferences/environment.svelte.ts';

    interface Props {
        container: Container;
    }

    let { container }: Props = $props();

    const running = $derived(container.state === 'running');
    const has_shell = $derived(container.shell !== false);
    const list = $derived(runs[container.id] ?? []);

    let command = $state('');
    let shell_on = $state(true);
    let folder = $state('');
    let user = $state('');
    let timeout = $state(60);

    // The longest timeout the engine takes: Preferences' Longest Run Timeout, 0 for no cap.
    onMount(() => { if (!environment.loaded) void loadEnvironment(); });
    const most = $derived.by(() => {
        const set = Number(environment.variables.find((v) => v.name === 'JIG_CONTAINER_RUN_MOST')?.value || NaN);
        return Number.isFinite(set) ? Math.max(0, set) : 86400;
    });

    function send(): void {
        if (!running || !command.trim()) return;
        void startRun(container.id, { command, shell: shell_on && has_shell, folder: folder.trim(), user: user.trim(), timeout });
    }

    function keyed(e: KeyboardEvent): void {
        if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
            e.preventDefault();
            send();
        }
    }

    async function copy(run: ContainerRun): Promise<void> {
        try {
            await copyText(run.plain());
            report('info', rpt('Copied the output'));
        } catch {
            report('error', rpt('This page may not copy to the clipboard'));
        }
    }

    function title(r: ContainerRun): string {
        switch (r.step) {
            case 'running': return t('Running…');
            case 'done':    return t('Exited with {code}', { code: r.exit_code ?? '?' });
            case 'timeout': return t('Took too long');
            case 'stopped': return t('Stopped');
            default:        return t('Couldn’t run it');
        }
    }

    // How what still ran was ended, when it was stopped.
    function ending(r: ContainerRun): string {
        if (r.step !== 'stopped') return '';
        switch (r.ending) {
            case 'ended':
            case 'gone':     return t('JIG ended what it ran.');
            case 'killed':   return t('It didn’t end when asked, so JIG killed it.');
            case 'left':     return t('JIG couldn’t end it: it may still be running in the container.');
            case 'no_shell': return t('This container has no shell to end it with: it may still be running there.');
            default:         return '';
        }
    }

    const items = $derived<TimelineItem[]>(
        list.map((r): TimelineItem => {
            const at = clockTime(r.started / 1000);
            return {
                title: title(r),
                date: r.duration_ms != null ? t('{time}, {took}', { time: at, took: duration(r.duration_ms) }) : at,
                icon: 'lucide:square-terminal',
                variant: r.step === 'running' ? 'info' : r.step === 'done' ? (r.exit_code === 0 ? 'success' : 'error') : r.step === 'failed' ? 'error' : 'warning'
            };
        })
    );

</script>

<div class="rp">
    {#if !running}
        <div class="rp-muted">{t('{name} isn’t running: start it to run commands in it.', { name: container.name })}</div>
    {/if}
    <TextArea compact aria_label={t('Command')} placeholder={t('A command, such as ls -la /')} rows={3} bind:value={command} onkeydown={keyed} disabled={!running} />
    <div class="rp-row">
        <div data-tooltip={has_shell ? tip('Run it as a line for the container’s sh, so pipes, wildcards, && and variables work') : tip('This container has no shell; the command runs directly')}>
            <Switch compact label={t('Shell')} checked={shell_on && has_shell} disabled={!has_shell || !running} onchange={(on) => (shell_on = on)} />
        </div>
        <Button size="xs" compact variant="solid" icon="lucide:send" disabled={!running || !command.trim()} tooltip={tip('Run it in the container (Ctrl+Enter)')} onclick={send}>{t('Send')}</Button>
    </div>
    {#if !has_shell}
        <div class="rp-muted">{t('This container has no shell, so the command runs directly: no pipes, wildcards or variables.')}</div>
    {/if}
    <CollapsibleSection compact open={false} title={t('More')}>
        <div class="rp-more">
            <TextField compact label={t('Working Folder')} placeholder={t('The image’s own')} bind:value={folder} />
            <TextField compact label={t('User')} placeholder={t('The image’s own')} bind:value={user} />
            <NumberField compact integer label={t('Timeout')} value={timeout} min={0} max={most || undefined} soft_max={600} step={1} onchange={(v) => (timeout = Math.round(v))} aria_label={t('Timeout in seconds, 0 for none')} />
        </div>
    </CollapsibleSection>

    {#if list.length}
        <Timeline compact {items}>
            {#snippet detail(_, i)}
                {@const r = list[i]}
                {#if r}
                    <div class="rp-run">
                        <div class="rp-command" translate="no">{r.form.command}</div>
                        {#if r.error}<div class="rp-error" translate="no">{r.error}</div>{/if}
                        {#if r.step === 'timeout'}
                            <div class="rp-muted">{t('Commands here aren’t interactive: anything that asks for input or redraws the screen needs the Console.')}</div>
                        {/if}
                        {#if ending(r)}<div class="rp-muted">{ending(r)}</div>{/if}
                        {#if r.cut.length}<div class="rp-muted">{t('Only the first 10 MB of each stream is kept.')}</div>{/if}
                        <RunOutput run={r} />
                        <div class="rp-actions">
                            {#if r.step === 'running'}
                                <Button size="xs" variant="ghost" icon="lucide:square" onclick={() => void stopRun(r)}>{t('Stop')}</Button>
                            {:else if r.lines.length}
                                <Button size="xs" variant="ghost" icon="lucide:copy" onclick={() => void copy(r)}>{t('Copy Output')}</Button>
                            {/if}
                        </div>
                    </div>
                {/if}
            {/snippet}
        </Timeline>
    {/if}
</div>

<style>

    .rp {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

    .rp-row {
        display:         flex;
        align-items:     center;
        justify-content: space-between;
        gap:             var(--space-sm);
    }

    .rp-more {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .rp-muted { color: var(--colour-text-secondary); font-size: var(--font-size-xs); }

    /* The Timeline's items are bare `li`s, which the base layer sizes for body text. */
    .rp-run {
        display:        flex;
        flex-direction: column;
        align-items:    flex-start;
        gap:            var(--space-2xs);
        width:          100%;
        font-size:      var(--font-size-xs);
    }

    .rp-command {
        font-family:   var(--font-family-mono);
        white-space:   pre-wrap;
        overflow-wrap: anywhere;
    }

    .rp-error { color: var(--colour-feedback-error-text); }

    .rp-actions:empty { display: none; }

</style>
