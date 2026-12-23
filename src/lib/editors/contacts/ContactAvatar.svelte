<!-- A contact's photo, or its name's first letter while it has none. -->
<script lang="ts">

    import Avatar from '#lib/components/Avatar.svelte';
    import { photoUrl, type Contact } from './contacts.svelte.ts';

    interface Props {
        contact: Pick<Contact, 'id' | 'name' | 'has_photo' | 'updated'>;
        size?:   string;
    }

    let { contact, size = 'var(--size-xl)' }: Props = $props();

</script>

<Avatar profile_picture={contact.has_photo ? photoUrl(contact) : undefined} name={contact.name || undefined} {size} />
