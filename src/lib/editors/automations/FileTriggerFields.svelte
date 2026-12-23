<!-- A File changed trigger's fields (docs/architecture/file-watching.md#the-trigger), as n8n's Local
     File Trigger has them: the folder, picked in the file dialog or typed, how deep into its
     subfolders, the names it takes, which changes, and what happens to changes made while JIG was
     off. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    import Button from '#lib/components/Button.svelte';
    import MultiSelect from '#lib/components/MultiSelect.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { chooseFile } from '#lib/editors/files/file-dialog.svelte.ts';
    import { shortPath } from '#lib/editors/files/files.svelte.ts';
    import type { FileChange, Trigger, TriggerInfo } from './automations.svelte.ts';

    interface Props {
        trigger:  TriggerInfo;
        onchange: (changes: Partial<Trigger>) => void;
    }

    let { trigger: tr, onchange }: Props = $props();

    const CHANGES = $derived([
        { value: 'created', label: t('Created') },
        { value: 'changed', label: t('Changed') },
        { value: 'deleted', label: t('Deleted') }
    ]);

    // How deep: the folder alone, a few levels of subfolders, or all of them; a depth set
    // elsewhere (Update Automation) is offered as it is.
    const DEPTHS = $derived.by(() => {
        const list = [
            { value: '0', label: t('This folder only') },
            { value: '1', label: t('And its subfolders') },
            { value: '2', label: t('Two levels down') },
            { value: '-1', label: t('All subfolders') }
        ];
        const depth = tr.depth ?? 0;
        if (!list.some((o) => o.value === String(depth))) list.splice(3, 0, { value: String(depth), label: t('{n} levels down', { n: depth }) });
        return list;
    });

    const MISSED = $derived([
        { value: 'skip', label: t('Skip them'), description: tip('Files changed while JIG was off are skipped') },
        { value: 'run_each', label: t('Run for each'), description: tip('A run for each file, oldest first, a hundred at most') }
    ]);

    function pick() {
        chooseFile({
            title: t('Choose the Folder to Watch'),
            action: t('Accept'), action_icon: 'lucide:check', mode: 'folder',
            start: tr.folder || undefined,
            onpick: async (path) => onchange({ folder: await shortPath(path) })
        });
    }

    const text = (e: Event) => (e.currentTarget as HTMLInputElement).value;
    const stop = (e: KeyboardEvent) => {
        e.stopPropagation();
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
    };

</script>

<div class="ft-folder">
    <div class="ft-grow">
        <TextField
            compact
            label={t('Folder')}
            placeholder={t('None chosen')}
            helper={tip('A folder on the engine’s machine; a relative path is in the files folder')}
            value={tr.folder ?? ''}
            onchange={(e) => onchange({ folder: text(e).trim() })}
            onkeydown={stop}
        />
    </div>
    <Button size="xs" compact variant="ghost" icon="lucide:folder-open" aria_label={t('Choose Folder')} tooltip={tip('Choose a folder in the file dialog')} onclick={pick} />
</div>
<Select compact label={t('Depth')} options={DEPTHS} value={String(tr.depth ?? 0)} onchange={(o) => o && onchange({ depth: Number(o.value) })} />
<TextField
    compact
    label={t('Names')}
    placeholder={t('Any')}
    helper={tip('Patterns separated by commas, such as *.pdf, *.png; any file when empty')}
    value={tr.pattern ?? ''}
    onchange={(e) => onchange({ pattern: text(e).trim() })}
    onkeydown={stop}
/>
<MultiSelect compact label={t('When a file is')} placeholder={t('None')} options={CHANGES} value={tr.changes ?? ['created']} onchange={(v) => onchange({ changes: v as FileChange[] })} />
<Select compact label={t('If missed')} options={MISSED} value={tr.missed ?? 'skip'} onchange={(o) => o && onchange({ missed: o.value as Trigger['missed'] })} />
<div class="ft-note">{t('Each file runs it once it has stopped growing, but not for files its own runs write. Hidden files and partial downloads are left out.')}</div>

<style>

    .ft-folder {
        display:     flex;
        align-items: flex-end;
        gap:         var(--space-3xs);
    }

    .ft-grow { flex: 1; min-width: 0; }

    .ft-note { color: var(--colour-text-tertiary); }

</style>
