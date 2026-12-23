<!-- Save as Document's question (docs/editors/text-editor/files.md#save-as-document), asked each
     time. For a Markdown made from a document: replace it, written in its own styles, or save a
     copy where the file dialog says. For any other: a template, or JIG's own styles, then where.
     Either can be kept saving to what's written, named in the Markdown's front matter. -->
<script lang="ts">

    import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Checkbox from '#lib/components/Checkbox.svelte';
    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import RadioGroup from '#lib/components/RadioGroup.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { chooseFile } from '../files/file-dialog.svelte.ts';
    import { baseName, failed, parent, shortPath } from '../files/files.svelte.ts';
    import { writeDocument, type Writing } from './as-document.ts';
    import { extOf, TEMPLATES, WRITTEN } from './document-front.ts';

    interface Props {
        writing: Writing;
        onclose: () => void;
    }

    let { writing, onclose }: Props = $props();

    let choice = $state('replace');
    let template = $state('');
    let link = $state(false);
    /** The file dialog is open for a template, so this steps aside. */
    let choosing = $state(false);

    const name = $derived(writing.document ? baseName(writing.document) : '');

    function write(w: Writing, to: string, model: string, linked: boolean) {
        writeDocument(w, to, model, linked).catch((e) => failed(e, (error) => rpt("Couldn't save {name}: {error}", { name: baseName(to), error })));
    }

    function choose_template() {
        choosing = true;
        chooseFile({
            title: t('Choose a Template'),
            action: t('Choose'),
            action_icon: 'lucide:check',
            mode: 'open',
            extensions: TEMPLATES,
            start: (template && parent(template)) || parent(writing.markdown) || undefined,
            // As short as it can be said: from the files folder, or home.
            onpick: async (path) => {
                template = await shortPath(path).catch(() => path);
                choosing = false;
            },
            oncancel: () => (choosing = false)
        });
    }

    /** Closed first, so `writing` goes with it: what's written is kept here. */
    function confirm() {
        const w = writing;
        const [replacing, linked] = [!!w.document && choice === 'replace', link];
        // A copy is in the document's styles; a new one in the template's.
        const model = w.document ? (w.exists ? w.document : '') : template.trim();
        onclose();
        if (replacing && w.document) {
            write(w, w.document, model, false);
            return;
        }
        const from = w.document ?? w.markdown;
        const ext = w.document ? extOf(w.document) : /\.(odt|ott)$/i.test(model) ? 'odt' : 'docx';
        const stem = baseName(from).replace(/\.[^.]*$/, '');
        chooseFile({
            title: w.document ? t('Save a Copy of “{name}”', { name: baseName(w.document) }) : t('Save “{name}” as a Document', { name: baseName(w.markdown) }),
            action: t('Save'),
            action_icon: 'lucide:save-all',
            mode: 'save',
            extensions: w.document ? [`.${ext}`] : WRITTEN.map((x) => `.${x}`),
            extension: `.${ext}`,
            name: `${stem}.${ext}`,
            start: parent(from) || undefined,
            onpick: (to) => write(w, to, model, linked)
        });
    }

</script>

{#if !choosing}
    {#if writing.document}
        <ConfirmDialog
            open
            title={t('Save “{markdown}” as “{name}”?', { markdown: baseName(writing.markdown), name })}
            description={writing.exists
                ? tip('It’s written in the document’s own styles, page, headers and footers, its text this Markdown’s; what Markdown left out of it isn’t kept.')
                : tip('{name} isn’t there any more, so it’s written in JIG’s own styles.', { name })}
            variant={choice === 'replace' && writing.exists ? 'danger' : 'default'}
            confirm_label={choice === 'replace' ? (writing.exists ? t('Replace') : t('Save')) : t('Save a Copy…')}
            onconfirm={confirm}
            oncancel={onclose}
            onclose={onclose}
        >
            <RadioGroup
                aria_label={t('Where it’s saved')}
                bind:value={choice}
                items={[
                    { value: 'replace', label: writing.exists ? t('Replace {name}', { name }) : t('Save as {name}', { name }) },
                    { value: 'copy', label: t('Save a copy…') }
                ]}
            />
            {#if choice === 'copy'}
                <Checkbox label={t('Keep saving to the copy')} tooltip={tip('Name the copy in this Markdown’s front matter, so Save as Document writes to it from now on')} checked={link} onchange={(v) => (link = v)} />
            {/if}
        </ConfirmDialog>
    {:else}
        <ConfirmDialog
            open
            title={t('Save “{markdown}” as a document', { markdown: baseName(writing.markdown) })}
            description={tip('It’s written as a Word or LibreOffice document where you choose, in a template’s styles, page, headers and footers, or JIG’s own.')}
            confirm_label={t('Choose Where…')}
            onconfirm={confirm}
            oncancel={onclose}
            onclose={onclose}
        >
            <div class="sad-fields">
                <TextField label={t('Template')} placeholder={t('None: JIG’s own styles')} bind:value={template}>
                    {#snippet suffix()}
                        <Button size="xs" compact variant="ghost" icon="lucide:folder-open" tooltip={tip('Choose a DOCX, DOTX, ODT or OTT in the file dialog')} onclick={choose_template} />
                    {/snippet}
                </TextField>
                <Checkbox label={t('Keep saving to this document')} tooltip={tip('Name it in this Markdown’s front matter, so Save as Document writes to it from now on')} checked={link} onchange={(v) => (link = v)} />
            </div>
        </ConfirmDialog>
    {/if}
{/if}

<style>

    .sad-fields {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-md);
    }

</style>
