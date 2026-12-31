<!-- The File Browser's question before deleting (docs/editors/file-browser/trash.md): into JIG's
     trash, where it can be restored, or permanently (Shift+Delete, or what can't go to the trash,
     with the engine's reason). -->
<script lang="ts">

    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import type { Browser } from './browser.svelte.ts';
    import { reallyDelete } from './file-ops.ts';
    import { baseName } from './files.svelte.ts';
    import { trash } from './trash.svelte.ts';

    interface Props {
        b: Browser;
    }

    let { b }: Props = $props();

    const d = $derived(b.confirm_delete!);
    const one = $derived(d.paths.length === 1);
    const days = $derived(trash.kept_days);

    const title = $derived(
        d.permanently
            ? (one ? t('Delete “{name}” permanently?', { name: baseName(d.paths[0]) }) : t(['Delete {n} item permanently?', 'Delete {n} items permanently?'], { n: d.paths.length }))
            : (one ? t('Delete “{name}”?', { name: baseName(d.paths[0]) }) : t(['Delete {n} item?', 'Delete {n} items?'], { n: d.paths.length }))
    );

    const description = $derived.by(() => {
        if (d.why) return tip("{why}. This can't be undone.", { why: d.why });
        if (d.permanently) {
            return d.inside
                ? tip(["Everything inside goes too: {n} item. Nothing goes to the trash, and this can't be undone.", "Everything inside goes too: {n} items. Nothing goes to the trash, and this can't be undone."], { n: d.inside })
                : tip("It doesn't go to the trash, and this can't be undone.");
        }
        return d.inside
            ? tip(['Everything inside goes too: {n} item. It all goes to the trash, kept {days} days, where you can restore it.', 'Everything inside goes too: {n} items. It all goes to the trash, kept {days} days, where you can restore it.'], { n: d.inside, days })
            : tip(['It goes to the trash, kept {days} days, where you can restore it.', 'They go to the trash, kept {days} days, where you can restore them.'], { n: d.paths.length, days });
    });

    const close = () => (b.confirm_delete = null);

</script>

<ConfirmDialog
    open
    {title}
    {description}
    variant="danger"
    confirm_label={d.permanently ? t('Delete Permanently') : t('Move to Trash')}
    onconfirm={() => void reallyDelete(b)}
    oncancel={close}
    onclose={close}
/>
