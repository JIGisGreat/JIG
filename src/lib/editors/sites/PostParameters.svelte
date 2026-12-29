<!-- A post's fields for its template (docs/editors/sites/list-and-sidebar.md#the-sidebar): each
     parameter of the Web Template it's drawn in that JIG doesn't fill, as the engine gives them
     (`post_fields`), with its type's widget, written to the record field it names. -->
<script lang="ts">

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
        key:   string;
        param: LayoutParameter;
    }

    // Asked again when another post or template is shown, the template's parameters change, or
    // the record gains or loses a field.
    const asked = $derived(JSON.stringify([site.id, draft.id, template, layout?.parameters, Object.keys(draft.record ?? {})]));
    let got = $state.raw<{ post: string; fields: PostField[] }>({ post: '', fields: [] });
    const fields = $derived(got.post === draft.id ? got.fields : []);

    $effect(() => {
        const [sid, post] = JSON.parse(asked) as string[];
        let stale = false;
        void siteCall<{ fields: PostField[] }>('GET', `/api/sites/${encodeURIComponent(sid)}/posts/fields?post=${encodeURIComponent(post)}`, undefined, true)
            .then((r) => { if (r && !stale) got = { post, fields: r.fields }; })
            .catch(() => {});
        return () => { stale = true; };
    });

    const propOf = (type: string, id: string) => (type ? describe(type).props : BACKGROUND_PROPS).find((p) => p.id === id);

    // What's typed in each JSON field, by post and parameter.
    const typed = new Map<string, string>();

    const shown = (v: unknown, param: LayoutParameter) => (param.type === 'json' ? jsonText(v, typed.get(`${draft.id}:${param.id}`)) : v);

    function write(key: string, param: LayoutParameter, v: unknown) {
        if (param.type !== 'json' || typeof v !== 'string') return draft.setField(key, v);
        typed.set(`${draft.id}:${param.id}`, v);
        draft.setField(key, jsonValue(v));
    }

</script>

{#each fields as { param, key } (param.id)}
    {@const socket = interfaceInput({ id: param.id, name: param.name, type: param.type, default: param.default, description: param.description }, { ...(layout ? paramHints(layout, param.id, propOf) : {}), fields: param.fields })}
    {#key `${draft.id}:${param.id}`}
        <div data-tooltip={param.description || undefined}>
            <SocketWidget {socket} value={shown(draft.values[key] ?? socket.input?.default, param)} onchange={(v) => write(key, param, v)} />
        </div>
    {/key}
{/each}
