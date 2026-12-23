<!-- A Form (docs/library/sites/forms.md#forms): what's inside it, and its button. In a widget the
     button fires Submit, which runs what it's set to. On a published page it's an HTML form whose
     controls are plain fields named for the site (./page-forms.ts, ./PageField.svelte), with its
     hidden fields, a trap a person never sees, and its thank-you and its failure, each shown by
     CSS when the public server sends the visitor back to it (`#jig-sent-<id>`), so it needs no
     script but the site's own, which proves the work and sends it. -->
<script lang="ts">

    import { setContext, type Snippet } from 'svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import { FORM_NAMES, pageForm } from './page-forms.ts';
    import type { LayoutComponent, WidgetInstance } from './layouts.svelte.ts';

    interface Props {
        inst:   WidgetInstance;
        c:      LayoutComponent;
        edit:   boolean;
        kids:   LayoutComponent[];
        inside: Snippet<[LayoutComponent[]]>;
    }

    let { inst, c, edit, kids, inside }: Props = $props();

    const str = (id: string) => String(inst.prop(c, id) ?? '');
    const site = $derived(inst.scope.startsWith('publish'));
    const names = $derived(site ? pageForm(inst.components, c, (x, id) => inst.prop(x, id)).names : {});
    setContext(FORM_NAMES, () => names);

</script>

{#if site}
    <form class="fw" data-jig-form={c.id} method="post">
        <div class="fw-fields">{@render inside(kids)}</div>
        <input type="hidden" name="_jig_form" value={c.id} />
        <input type="hidden" name="_jig_page" value="" />
        <input type="hidden" name="_jig_token" value="" />
        <input type="hidden" name="_jig_nonce" value="" />
        <div class="fw-trap" aria-hidden="true">
            <input type="text" name="website" tabindex="-1" autocomplete="off" aria-label={t('Website')} />
        </div>
        <div class="fw-end">
            <Button type="submit" size="sm">{str('submit') || t('Send')}</Button>
        </div>
        <div class="fw-said" id="jig-sent-{c.id}" role="status" translate="no">{str('message')}</div>
        <div class="fw-said fw-failed" id="jig-failed-{c.id}" role="alert">{t('It wasn’t sent. Try again in a few minutes.')}</div>
    </form>
{:else}
    <div class="fw">
        <div class="fw-fields">{@render inside(kids)}</div>
        <div class="fw-end">
            <Button size="sm" disabled={edit} onclick={() => inst.fire(c, 'submit')}>{str('submit') || t('Send')}</Button>
        </div>
    </div>
{/if}

<style>

    .fw {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        margin:         0;
    }

    .fw-fields {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .fw-end {
        display:         flex;
        justify-content: flex-end;
    }

    /* Off the page, not hidden, so a bot filling in every field fills it in too. */
    .fw-trap {
        position:           absolute;
        inset-inline-start: -100rem;
        inline-size:        1px;
        block-size:         1px;
        overflow:           hidden;
    }

    .fw-said {
        display:       none;
        padding:       var(--space-xs) var(--space-sm);
        border-radius: var(--radius-md);
        background:    var(--colour-feedback-success-subtle);
        color:         var(--colour-feedback-success-text);
    }

    .fw-said:target { display: block; }

    .fw-failed {
        background: var(--colour-feedback-error-subtle);
        color:      var(--colour-feedback-error-text);
    }

</style>
