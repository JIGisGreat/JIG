"""What a workflow shows in the window (docs/architecture/operations/window.md#show), tells the user
(#notify) and plays (#play-sound, #play-media), through the same operations as `POST /api/show`,
`POST /api/notifications`, `POST /api/sounds/play` and `POST /api/media/play`."""

from ... import media as media_values
from ...node import Input, Node, Output, node
from ...operations.errors import Invalid
from ...operations.notifying import NO_SOUND, SOUNDS, sound_name
from ...operations.showing import EDITORS
from ..common import RELATIVE, icon_field

_SOUNDS = [(s, sound_name(s)) for s in SOUNDS]


@node(
    "system.show",
    label="Show",
    category="System",
    side_effects="Changes what the window shows",
    search=("open", "go to", "window", "editor"),
)
class Show(Node):
    """Show one thing in the window, where the command palette opens it: what a key names, as
    Find Anything gives it (agent:…, task:…, a workflow's lib:…), a workspace by its name or id
    (workspace:Home), a page of JIG's docs in a Docs editor, a heading's anchor after it
    (doc:docs/editors/window/forms.md#tooltips, as Read Doc names them), a file or folder by its
    path, or an editor (its area found, or made as Preferences › Interface › Open Editors says). It
    shows in the window the run was started from (Run, a dashboard's button, a chat); a run with
    none, an automation's, offers it in the tray instead.
    Outputs what it showed, as Find Anything gives it, and whether it was shown."""

    what = Input(
        str,
        default="",
        description="A key as Find Anything gives it, workspace: and a workspace's name, doc: "
        "and a page of the docs, or a file's or folder's path",
    )
    editor = Input(
        "enum",
        options=[("", "None"), *EDITORS.items()],
        default="",
        description="An editor to show instead",
    )
    shown_item = Output("json", id="item", name="Item")
    shown = Output(bool, description="Whether there was a window to show it in")

    async def run(self, what: str, editor: str) -> dict:
        got = await self.ctx.ops.show(what, editor, self.ctx.cause)
        shown = got.pop("shown")
        return {"item": got, "shown": shown}


@node(
    "system.notify",
    label="Notify",
    category="System",
    cache=False,
    live=False,
    icon="lucide:bell",
    search=("notification", "toast", "alert", "tell", "tray"),
)
class Notify(Node):
    """Tell the user something: a notification in the tray, listed and dismissed as its others
    are (List Notifications and Dismiss Notifications too), with a toast in every window and a
    desktop notification when they're on; or with Toast Only, a toast alone, in the window the
    run was started from, or every window from an automation's run. Clicking it shows what Show
    or Editor names, as the Show node takes them, if either is given. Sound is the one it makes:
    Default a notification's, None, or any of the window's sounds, played with the pack chosen in
    Preferences; Mute, Do Not Disturb and the sound switch “Notifications and reminders” still
    decide. Do Not Disturb holds its toasts. Outputs the notification, with its id (empty for a
    toast)."""

    title = Input(str, default="", description="What it says")
    text = Input(str, default="", description="What it says under that; empty for nothing")
    icon = icon_field()
    show = Input(
        str,
        default="",
        description="What clicking it shows, as Show takes it: a key as Find Anything gives it, "
        "workspace: and a workspace's name, or a file's or folder's path; empty for nothing",
    )
    editor = Input(
        "enum",
        options=[("", "None"), *EDITORS.items()],
        default="",
        description="An editor clicking it shows instead",
    )
    toast_only = Input(
        bool,
        name="Toast Only",
        default=False,
        description="A toast alone, not kept in the tray",
    )
    sound = Input(
        "enum",
        options=[("", "Default"), (NO_SOUND, "None"), *_SOUNDS],
        default="",
        description="The sound it makes: Default a notification's, None, or one of the window's",
    )
    notification = Output("json")
    notice_id = Output(str, id="id", name="ID")

    async def run(
        self,
        title: str,
        text: str,
        icon: str,
        show: str,
        editor: str,
        toast_only: bool,
        sound: str,
    ) -> dict:
        ops = self.ctx.ops
        got = await ops.notify(title, text, icon, show, editor, toast_only, self.ctx.cause, sound)
        return {"notification": got, "id": got["id"]}


@node(
    "system.play_sound",
    label="Play Sound",
    category="System",
    cache=False,
    live=False,
    icon="lucide:volume-2",
    search=("sound", "audio", "beep", "chime", "alert", "uisfx"),
)
class PlaySound(Node):
    """Play one of the window's sounds (docs/editors/window/tray.md#sounds), with the pack chosen in
    Preferences › Interface › Sounds, in the window the run was started from, or every window
    from an automation's run. Mute, Do Not Disturb and the sound switch “A workflow plays a
    sound” still decide. Passes the sound's name through, so it can be linked on toward the
    Group Output (which is what makes it run), and whether a window was open to hear it."""

    sound = Input("enum", options=_SOUNDS, default="notification", description="The sound")
    played = Output(str, id="sound", name="Sound")
    heard = Output(bool, description="Whether a window took it, with Mute off")

    async def run(self, sound: str) -> dict:
        # On the event loop, where the events' listeners are.
        return self.ctx.ops.play_sound(sound, self.ctx.cause)


@node(
    "system.play_media",
    label="Play Media",
    category="System",
    cache=False,
    live=False,
    icon="lucide:circle-play",
    search=("play", "audio", "sound", "speech", "read aloud", "music", "listen"),
    # One line, not the docstring: tooltips break where a docstring is wrapped.
    description=(
        "Play Media's sound in the window the run was started from, or the one used most recently "
        "from an automation's run: what Speak Text says, a song, a video's sound (seeing a video is "
        "the Media Player's). It plays in the background under the master volume, the status bar "
        "saying what's playing with a button that stops it, and in place of what Play Media played "
        "before. Mute holds it back, the window saying so; Do Not Disturb doesn't, as it's played on "
        "purpose. Media that needs encoding first, a recipe with steps, is made ready before it "
        "plays. Passes the Media through, so it can be linked on toward the Group Output (which is "
        "what makes it run), and whether a window took it with Mute off."
    ),
)
class PlayMedia(Node):
    media = Input(
        "media",
        name="Media",
        description="The Media to play, as the step before gave it (Speak Text's, Load Media's…): "
        f"its media:<id> reference, or its source and steps, or a file's path. {RELATIVE}",
    )
    played = Output("media", id="media", name="Media")
    heard = Output(bool, description="Whether a window took it, with Mute off")

    async def run(self, media: object) -> dict:
        try:
            recipe = media_values.recipe(media, self.ctx.path(""))
        except media_values.Invalid as e:
            raise Invalid(str(e)) from e
        return await self.ctx.ops.play_media(recipe, self.ctx.cause)
