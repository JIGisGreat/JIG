"""Show Widget in Chat and Keep Widget from Chat, through the operations the Chat editor's
widgets use (docs/editors/chat/widgets.md)."""

from typing import Any

from ...node import Input, Node, Output, node
from ...operations.errors import Invalid
from .chats import CHAT, chat_for


@node(
    "chats.show_widget",
    label="Show Widget in Chat",
    category="Chats",
    cache=False,
    icon="lucide:layout-dashboard",
    search=("widget", "form", "layout", "show"),
)
class ShowWidgetInChat(Node):
    """Show a widget in a chat, drawn and working under the reply: a saved widget by its key,
    or a layout made for the chat, a layout document in the Layout Editor's format, kept with
    the message. In a chat's own turn it joins the reply; otherwise it's a message of its own.
    An agent shows one only in its own chat. Outputs the chat's id and the widget's there."""

    chat = Input(str, default="this", suggest="chats", description=CHAT)
    widget = Input(
        str, suggest="layouts", description="A saved widget's key (layout:…); empty for Layout"
    )
    layout = Input(
        "json",
        default={},
        description="A widget of its own for the chat, as Get Layout gives one; or Widget",
    )
    parameters = Input(
        "json", default={}, description="Its parameters' values, each by its name or id"
    )
    out = Output(str, id="chat", name="Chat")
    shown = Output(str, id="widget", name="Widget")

    async def run(self, chat: str, widget: str, layout: Any, parameters: Any) -> dict:
        chat = chat_for(self.ctx, chat)
        # It asks no one, so an agent adds only to the chat it's answering: another's is
        # Append to Chat's, which asks first (docs/editors/chat/widgets.md).
        if self.ctx.agent and chat != self.ctx.chat:
            raise Invalid("an agent shows a widget only in the chat it's answering")
        # A widget's data source runs as its chat's, but it's no turn with a reply to join.
        turn = chat == self.ctx.chat and "widget" not in (self.ctx.run.get("source") or {})
        got = await self.ctx.ops.show_widget_in_chat(
            chat,
            widget,
            layout or None,
            parameters,
            turn=turn,
            agent=self.ctx.agent,
            cause=self.ctx.cause,
        )
        return {"chat": got["chat"], "widget": got["widget"]}


@node(
    "chats.keep_widget",
    label="Keep Widget from Chat",
    category="Chats",
    icon="lucide:layout-dashboard",
    side_effects="Saves a widget as a layout of yours",
    search=("widget", "layout", "keep", "save"),
)
class KeepWidgetFromChat(Node):
    """Keep a widget an agent made for a chat as one of your layouts, as Keep as Widget does:
    the message names it and still shows its own copy, so the chat stays as it was. One kept
    already is given again. Outputs the layout's key."""

    chat = Input(str, default="this", suggest="chats", description=CHAT)
    message = Input(str, description="The message's id, as Get Chat gives it")
    widget = Input(
        str, description="The widget's id in the message, as Show Widget in Chat gives it"
    )
    out = Output(str, id="layout", name="Layout")

    async def run(self, chat: str, message: str, widget: str) -> dict:
        chat = chat_for(self.ctx, chat)
        got = await self.ctx.ops.keep_chat_widget(chat, message, widget, cause=self.ctx.cause)
        return {"layout": got["key"]}
