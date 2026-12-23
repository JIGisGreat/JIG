<!-- The File Browser's path, in its header: the folders to it as a breadcrumb, which becomes a field
     to type a path in when clicked beside it. -->
<script lang="ts">

    import Breadcrumb from '#lib/components/Breadcrumb.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import type { Browser } from './browser.svelte.ts';
    import { crumbs } from './files.svelte.ts';

    interface Props {
        b: Browser;
    }

    let { b }: Props = $props();

    let editing = $state(false);
    let typed = $state('');

    const trail = $derived(
        (b.space.path ? crumbs(b.space.path, b.files_folder, t('Home', null, 'folder')) : []).map((c) => ({ label: c.label, onclick: () => b.go(c.path) }))
    );

    function start() {
        typed = b.space.path ?? '';
        editing = true;
    }

    function keydown(e: KeyboardEvent) {
        e.stopPropagation();
        if (e.key === 'Enter') {
            e.preventDefault();
            editing = false;
            if (typed.trim()) b.go(typed.trim());
        } else if (e.key === 'Escape') {
            editing = false;
        }
    }

</script>

<div class="fb-path" class:is-editing={editing}>
    {#if editing}
        <TextField compact aria_label={t('Folder')} bind:value={typed} onkeydown={keydown} onblur={() => (editing = false)} />
    {:else}
        <div class="fb-crumbs" role="button" tabindex="0" data-tooltip={tip('Click beside the path to type one')}
             onclick={(e) => e.target === e.currentTarget && start()}
             onkeydown={(e) => e.key === 'Enter' && start()}>
            <Breadcrumb compact items={trail} aria_label={t('Folder')} />
        </div>
        <Button size="xs" compact variant="ghost" icon="lucide:pencil" aria_label={t('Type a path')} tooltip={tip('Type a path')} onclick={start} />
    {/if}
</div>

<style>

    /* Sunk as the search field beside it is, which it becomes when clicked: as wide as the path,
       up to a share of the header, so the menus beside it still fit in a narrow area. */
    .fb-path {
        display:       flex;
        align-items:   center;
        gap:           var(--space-3xs);
        min-width:     0;
        max-width:     min(40rem, 28cqi);
        height:        var(--control-compact-height);
        padding-inline-start:  var(--space-2xs);
        background:    var(--control-compact-bg);
        border-radius: var(--control-compact-radius);
    }

    .fb-path:hover { background: var(--control-compact-bg-hover); }

    /* Typing a path: the field is the box, at its widest. */
    .fb-path.is-editing {
        width:         min(40rem, 28cqi);
        padding-inline-start:  0;
        background:    none;
    }

    .fb-crumbs {
        flex:        1;
        min-width:   0;
        overflow:    hidden;
        cursor:      text;
        white-space: nowrap;
    }

</style>
