<!-- An error page: the design system's 404 and other HTTP errors, a big status, a line under it
     and a way home. The app's error page draws it (src/routes/+error.svelte), and so does a
     site's missing page, drawn still in the site's theme
     (docs/library/sites/publishing-basics.md#a-missing-page), which takes the first line rather
     than one at random, as it runs no script. -->
<script lang="ts">

    import { onMount } from 'svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        status:   number;
        /** What went wrong, for an error that isn't a 404. */
        message?: string;
        /** Where its button goes. */
        home?:    string;
        /** A line at random once it's on the page; otherwise the first. */
        random?:  boolean;
    }

    let { status, message, home = '/', random = true }: Props = $props();

    const taglines = () => [
        t('Lost? This page is too.'),
        t('The page you wanted has left the building.'),
        t('Somewhere a developer is getting paged about this.'),
        t('We searched everywhere. Even the couch cushions.'),
        t('This page took a personal day.'),
        t("You found a secret room. Unfortunately it's empty."),
        t('Not all who wander are lost. You, however, are lost.'),
        t('This page exists in theory.'),
        t('Have you tried turning the internet off and on again?')
    ];

    let chosen = $state(0);
    const tagline = $derived(taglines()[chosen]);

    onMount(() => {
        if (random) chosen = Math.floor(Math.random() * taglines().length);
    });

</script>

<div class="error-page">
    <div class="error-inner text-glow">
        <p class="error-code">{status}</p>
        <p class="tagline">{status === 404 ? tagline : (message ?? t('Something went wrong.'))}</p>
        <a class="btn btn--lg btn--primary error-home" href={home}>{t('Back to Safety')}</a>
    </div>
</div>

<style>

    .error-page {
        display:         flex;
        flex-direction:  column;
        justify-content: center;
        align-items:     center;
        flex:            1;
        padding:         var(--space-md);
    }

    .error-inner {
        display:        flex;
        flex-direction: column;
        align-items:    center;
        text-align:     center;
        gap:            var(--space-sm);
    }

    .error-code {
        /* Intentionally oversized: a decorative display element, not body text, so it lives
           outside the normal type scale. */
        font-size:      clamp(6rem, 20vw, 14rem);
        font-weight:    var(--font-weight-bold);
        line-height:    1;
        color:          var(--colour-primary);
        letter-spacing: var(--font-leading-loose);
        margin:         0;
    }

    .tagline {
        font-size: var(--font-size-lg);
        margin:    0;
    }

    .error-home {
        margin-top:      var(--space-md);
        text-decoration: none;
    }

</style>
