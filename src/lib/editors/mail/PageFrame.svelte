<!-- The engine's page of a message's HTML or an event's description, in a frame where nothing can
     run: the Mail editor's and the Event editor's. Fetched with the session's key and given to the
     frame as its `srcdoc`, since a frame's own address would go with the cookie alone, which
     reads only pictures (docs/architecture/sign-in/sessions.md#sessions). The engine's policy is
     in the page, and the frame's sandbox keeps scripts and forms out, letting only links open. -->
<script lang="ts">

    interface Props {
        /** The engine's address for the page. */
        url:    string;
        title:  string;
        class?: string;
    }

    let { url, title, class: classes = '' }: Props = $props();

    let page = $state('');

    $effect(() => {
        const asked = url;
        let live = true;
        fetch(asked)
            .then((r) => (r.ok ? r.text() : ''))
            .then((text) => { if (live) page = text; })
            .catch(() => { if (live) page = ''; });
        return () => { live = false; };
    });

</script>

<iframe class={classes} {title} srcdoc={page} sandbox="allow-popups allow-popups-to-escape-sandbox" referrerpolicy="no-referrer"></iframe>
