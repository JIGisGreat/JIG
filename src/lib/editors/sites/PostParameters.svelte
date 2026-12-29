<!-- A post's fields for its template (docs/editors/sites/list-and-sidebar.md#the-sidebar): under
     the template's name, each parameter of the Web Template it's drawn in that JIG doesn't fill,
     as the engine gives them (`post_fields`), with its type's widget, written to the record field
     it names; then the record's fields the template doesn't use, to be seen. -->
<script lang="ts">

    import TextField from '#lib/components/TextField.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { interfaceInput } from '#lib/graph/registry.svelte.ts';
    import SocketWidget from '#lib/graph/SocketWidget.svelte';
    import { BACKGROUND_PROPS } from '../layout/background.ts';
    import { describe } from '../layout/components.ts';
    import { findLayout, type LayoutParameter } from '../layout/layouts.svelte.ts';
    import { jsonText, jsonValue, paramHints } from './post-params.ts';
    import type { PostDraft } from './post-draft.svelte.ts';
    import { siteCall, type SiteInfo } from './sites.svelte.ts';

    interface Props {
        site:     SiteInfo;
        draft:    PostDraft;
        /** The Web Template it's drawn in, by key. */
        template: string;
    }

    let { site, draft, template }: Props = $props();

    const layout = $derived(findLayout(template));
    interface PostField {
        key:      string;
        param:    LayoutParameter;
        /** Whose own a list gives in place of this one. */
        replaced: 'list' | 'list_posts' | null;
    }

    // Asked again when another post or template is shown, the template's parameters change, or
    // the record gains or loses a field.
    const asked = $derived(JSON.stringify([site.id, draft.id, template, layout?.parameters, Object.keys(draft.record ?? {})]));
    let got = $state.raw<{ post: string; fields: PostField[]; others: string[] }>({ post: '', fields: [], others: [] });
    const fields = $derived(got.post === draft.id ? got.fields : []);
    const others = $derived(got.post === draft.id ? got.others.filter((k) => (draft.values[k] ?? '') !== '') : []);

    $effect(() => {
        const [sid, post] = JSON.parse(asked) as string[];
        let stale = false;
        void siteCall<{ fields: PostField[]; others: string[] }>('GET', `/api/sites/${encodeURIComponent(sid)}/posts/fields?post=${encodeURIComponent(post)}`, undefined, true)
            .then((r) => { if (r && !stale) got = { post, fields: r.fields, others: r.others }; })
            .catch(() => {});
        return () => { stale = true; };
    });

    const propOf = (type: string, id: string) => (type ? describe(type).props : BACKGROUND_PROPS).find((p) => p.id === id);

    // What's typed in each JSON field, by post and parameter.
    let typed = $state<Record<string, string>>({});

    function writeJson(key: string, id: string, text: string) {
        typed[id] = text;
        const value = jsonValue(text);
        if (value !== undefined) draft.setField(key, value);
    }

    const stop = (e: KeyboardEvent) => e.stopPropagation();
    const shown = (v: unknown) => (typeof v === 'string' ? v : JSON.stringify(v));

</script>

{#if fields.length}
    <div class="pp-head" translate="no">{layout?.name}</div>
{/if}
{#each fields as { param, key, replaced } (param.id)}
    {@const socket = interfaceInput({ id: param.id, name: param.name, type: param.type === 'datetime' ? 'string' : param.type, default: param.default, description: param.description }, { ...(layout ? paramHints(layout, param.id, propOf, param.type) : {}), fields: param.fields })}
    {@const number = param.type === 'int' || param.type === 'float'}
    {#key `${draft.id}:${param.id}`}
        <div data-tooltip={param.description || undefined}>
            {#if param.type === 'json'}
                {@const id = `${draft.id}:${param.id}`}
                {@const text = typed[id] !== undefined && jsonValue(typed[id]) === undefined ? typed[id] : jsonText(draft.values[key] ?? param.default, typed[id])}
                <div class="nodrag" role="presentation" onkeydown={stop}>
                    <TextField compact label={param.name} value={text} error={jsonValue(text) === undefined ? t('Not JSON yet, so it isn’t saved') : undefined} oninput={(e) => writeJson(key, id, (e.currentTarget as HTMLInputElement).value)} />
                </div>
                {#if jsonValue(text) === undefined}<div class="pp-note pp-wrong">{t('Not JSON yet, so it isn’t saved')}</div>{/if}
            {:else}
                <SocketWidget {socket} value={draft.values[key] ?? (number ? param.default : socket.input?.default)}
                    onchange={(v) => draft.setField(key, v)} onclear={number ? () => draft.setField(key, null) : undefined} />
            {/if}
        </div>
        {#if replaced}
            <div class="pp-note">{replaced === 'list' ? t('On its own page only: a list gives its own {name}', { name: param.name }) : t('On its own page only: List Posts gives its own {name}', { name: param.name })}</div>
        {/if}
    {/key}
{/each}
{#if others.length}
    <div class="pp-head">{t('Not in the template')}</div>
    <dl class="pp-others" translate="no">
        {#each others as k (k)}
            <dt>{k}</dt>
            <dd>{shown(draft.values[k])}</dd>
        {/each}
    </dl>
{/if}

<style>

    .pp-head {
        margin-top:  var(--space-xs);
        font-weight: var(--font-weight-semibold);
    }

    .pp-note {
        font-size: var(--font-size-xs);
        color:     var(--colour-text-secondary);
    }

    .pp-wrong { color: var(--colour-feedback-error); }

    .pp-others {
        display:               grid;
        grid-template-columns: minmax(0, auto) minmax(0, 1fr);
        gap:                   var(--space-3xs) var(--space-xs);
        margin:                0;
    }

    .pp-others dt { color: var(--colour-text-secondary); overflow-wrap: anywhere; }

    .pp-others dd {
        margin:             0;
        display:            -webkit-box;
        -webkit-box-orient: vertical;
        -webkit-line-clamp: 3;
        line-clamp:         3;
        overflow:           hidden;
        overflow-wrap:      anywhere;
        user-select:        text;
    }

</style>
