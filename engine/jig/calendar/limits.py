"""The limits on what a calendar takes in (docs/communication/calendar/syncing.md#limits): an `.ics`
file imported, a subscribed calendar fetched, and an account's events synced. Read when they're
needed, so tests lower them."""

# The most an event's iCalendar may be, in bytes (`sizes.size`), imported, fetched or synced: its
# changed occurrences and the zones they name with it. Room for a file attached inline
# (ATTACH;VALUE=BINARY) of a few MB, as a contact's photo, and well past any without one.
MOST_EVENT = 8 * 1024 * 1024
# The most an `.ics` file imported may be, in bytes (as much as the API takes in one request,
# `bodies.MOST_BODY`), and how many events (VEVENTs, a changed occurrence each one too) an import
# or a subscribed calendar may hold: twenty years of seven a day.
MOST_FILE = 256 * 1024 * 1024
MOST_EVENTS = 50_000
