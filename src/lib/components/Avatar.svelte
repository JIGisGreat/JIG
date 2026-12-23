<script lang="ts">

    import Icon  from "./Icon.svelte";
    import Badge from "./Badge.svelte";

    type DisplayType  = 'picture' | 'initial' | 'icon';
    type BadgeType    = 'dot' | 'count' | 'status';
    type BadgeColour  = 'neutral' | 'primary' | 'accent' | 'success' | 'info' | 'warning' | 'error';
    type StatusType   = 'success' | 'info' | 'warning' | 'error' | 'unknown';

    interface Props {
        display?:         DisplayType;
        name?:            string;
        username?:        string;
        size?:            string;
        url?:             string;
        profile_picture?: string;
        icon?:            string;
        /** The icon's colour, as CSS. */
        icon_colour?:     string;
        badge?:           BadgeType;
        badge_count?:     number;
        badge_status?:    StatusType;
        badge_colour?:    BadgeColour;
    }

    let {
        display,
        profile_picture,
        name,
        username,
        size         = 'var(--size-3xl)',
        url,
        icon         = 'lucide:user',
        icon_colour  = 'var(--colour-primary-subtle)',
        badge,
        badge_count  = 0,
        badge_status = 'unknown',
        badge_colour = 'accent',
    }: Props = $props();

    const label = $derived(name ?? username);

    let img_failed = $state(false);
    $effect(() => { profile_picture; img_failed = false; });

    const mode: DisplayType = $derived(
        display                              ? display   :
        profile_picture && !img_failed       ? 'picture' :
        label                                ? 'initial' :
                                               'icon'
    );

</script>

<div class="avatar-wrap" style="--avatar-size: {size};">
    {#if url}
        <a href={url}>
            <div class="avatar">
                {#if mode === 'picture'}
                    <img src={profile_picture} alt={label} onerror={() => img_failed = true}>
                {:else if mode === 'initial'}
                    <span>{label?.[0]}</span>
                {:else}
                    <Icon {icon} size="calc(var(--avatar-size) * 0.5)" colour={icon_colour} />
                {/if}
            </div>
        </a>
    {:else}
        <div class="avatar">
            {#if mode === 'picture'}
                <img src={profile_picture} alt={label} onerror={() => img_failed = true}>
            {:else if mode === 'initial'}
                <span>{label?.[0]}</span>
            {:else}
                <Icon {icon} size="calc(var(--avatar-size) * 0.5)" colour={icon_colour} />
            {/if}
        </div>
    {/if}
    {#if badge}
        <div class="badge-wrap" class:badge-wrap-count={badge === 'count'}>
            <Badge
                type={badge}
                count={badge_count}
                status={badge_status}
                colour={badge_colour}
            />
        </div>
    {/if}
</div>

<style>

    a {
        text-decoration: none;
    }

    .avatar-wrap {
        position:   relative;
        display:    inline-flex;
        align-self: center;
    }

    .avatar {
        height:          var(--avatar-size);
        width:           var(--avatar-size);
        border-radius:   var(--radius-circle);
        border:          var(--border-width-md) solid var(--colour-accent);
        background:      var(--colour-primary);
        display:         flex;
        align-items:     center;
        justify-content: center;
        font-family:     var(--font-family-body);
        font-size:       calc(var(--avatar-size) * 0.4);
        overflow:        hidden;
        transition:      background var(--duration-fast) var(--ease-out),
                         border-color var(--duration-fast) var(--ease-out);
    }

    a .avatar:hover {
        background:   var(--colour-accent);
        border-color: var(--colour-primary);
    }

    .badge-wrap {
        position: absolute;
        top:      0;
        inset-inline-end:    0;
    }

    .badge-wrap-count {
        transform: translate(50%, -50%);
    }

    .badge-wrap-count :global(.count) {
        box-shadow: 0 0 0 2px var(--colour-bg-surface);
    }

    .avatar img {
        display: block;
        width:   100%;
        height:  100%;
        object-fit: cover;
    }

    .avatar span {
        text-transform: uppercase;
        color:          var(--colour-primary-subtle);
        transform:      translateY(0.1em);
        font-weight:    var(--font-weight-bold);
    }

</style>