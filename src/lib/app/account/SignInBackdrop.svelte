<!-- The sign-in screen's background
     (docs/architecture/sign-in/signing-in.md#what-shows-before-signing-in): what Preferences ›
     Themes › Background › Sign-in Screen sets, asked of the engine, which serves it without a
     session. Drawn as an area's is (`Backdrop`), without the window's stores, which aren't loaded
     before signing in. Reduce Motion is the browser's here, since the user's own setting isn't
     known yet. Nothing set, nothing is drawn. -->
<script lang="ts">

    import { onMount } from 'svelte';
    import Backdrop from '../Backdrop.svelte';
    import { asLayers, type EffectLayer } from '../effect-layers.ts';
    import { engineCallOrThrow } from '../engine.svelte.ts';

    interface Served {
        picture: string | null;
        dim:     number;
        blur:    number;
        layers:  unknown;
    }

    let shown = $state<{ picture: string | null; dim: number; blur: number; layers: EffectLayer[] } | null>(null);

    onMount(() => {
        engineCallOrThrow<Served>('GET', '/api/sign-in/background').then((got) => {
            const picture = got.picture ? `/api/sign-in/background/picture?v=${encodeURIComponent(got.picture)}` : null;
            const layers = asLayers(got.layers);
            if (picture || layers.length) shown = { picture, dim: got.dim, blur: got.blur, layers };
        }).catch(() => { /* an engine from before it: plain, as before */ });
    });

</script>

{#if shown}
    <Backdrop picture={shown.picture} dim={shown.dim} blur={shown.blur} layers={shown.layers} />
{/if}
