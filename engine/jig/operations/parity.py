"""Parity (docs/architecture/operations/parity.md): each capability the UI has
over the user's data, with its endpoints and its nodes or why it has none. A test keeps it
complete."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Capability:
    """Something the UI can do with the user's data, and how it's reached: its API endpoints
    ("METHOD /path" as routed) and its nodes, or why it has none."""

    name: str
    api: tuple[str, ...]
    nodes: tuple[str, ...] = ()
    why_no_node: str | None = None


PARITY: tuple[Capability, ...] = (
    Capability(
        "Run a workflow",
        ("POST /api/run",),
        ("core.group", "workflows.run"),
    ),
    Capability(
        "List and read saved workflows",
        ("GET /api/workflows", "GET /api/workflows/{wf_id}", "GET /api/targets/{key}"),
        ("workflows.list", "workflows.get"),
    ),
    Capability(
        "Save a workflow",
        ("PUT /api/workflows/{wf_id}",),
        # The document whole, as agents write one (docs/ai/building-workflows.md#saving);
        # Import File saves whole documents too.
        ("workflows.save", "workflows.import"),
    ),
    Capability(
        "Export and import",
        (
            "POST /api/export",
            "POST /api/prompts/{prompt_id}/export",
            "POST /api/import",
            "POST /api/import/inspect",
            # Inspect Package's Expected Fingerprint compares too.
            "POST /api/import/compare",
        ),
        (
            "workflows.export",
            "prompts.export",
            "sharing.share",
            "workflows.import",
            "sharing.inspect",
        ),
    ),
    Capability("Back up everything", ("POST /api/backup",), ("sharing.backup",)),
    # The export endpoints' `sign_package_with` (docs/library/sharing/signing.md#signing); their
    # nodes export unsigned.
    Capability(
        "Sign a package",
        ("POST /api/export", "POST /api/backup"),
        why_no_node="A signature lends the user's trust to everyone who trusts their key, which "
        "only the user may lend, never a workflow or an agent "
        "(docs/architecture/operations/how-it-works.md#the-exceptions)",
    ),
    Capability(
        "Trusted signers, listed and removed",
        ("GET /api/ssh/signers", "DELETE /api/ssh/signers"),
        ("sharing.list_trusted_signers", "sharing.remove_trusted_signer"),
    ),
    Capability(
        "Trust an MCP server",
        ("PUT /api/mcp/servers/{server_id}/trusted",),
        why_no_node="A trusted server's results don't make an agent's side effects ask, which "
        "only the user may decide, never a workflow, an agent or a token "
        "(docs/architecture/operations/how-it-works.md#the-exceptions)",
    ),
    Capability(
        "Read and change the limits on what goes out",
        ("GET /api/account/limits", "PUT /api/account/limits"),
        why_no_node="The limits keep JIG from being an attack tool, so only the user may raise "
        "them, never a workflow, an agent, an automation or a token "
        "(docs/architecture/operations/how-it-works.md#the-exceptions)",
    ),
    Capability(
        "Trust a signer",
        ("POST /api/ssh/signers",),
        why_no_node="Trusting a key is lasting trust in everything it signs later, which only "
        "the user may grant, never a workflow or an agent "
        "(docs/architecture/operations/how-it-works.md#the-exceptions)",
    ),
    Capability(
        "The Imports list",
        (
            "GET /api/imports",
            "GET /api/imports/{import_id}",
            "POST /api/imports/{import_id}/reset",
            "DELETE /api/imports/{import_id}",
            "POST /api/imports/{import_id}/forget",
        ),
        (
            "sharing.list_imports",
            "sharing.reset_import",
            "sharing.remove_import",
            "sharing.forget_import",
        ),
    ),
    Capability(
        # A saved workspace is data, not the window, which nothing drives
        # (docs/library/sharing/nodes-and-api.md#nodes). Save Workspace takes one of the window's by
        # name.
        "Saved workspaces",
        (
            "GET /api/workspaces",
            "GET /api/workspaces/{ws_id}",
            "POST /api/workspaces",
            "PUT /api/workspaces/{ws_id}",
            "PATCH /api/workspaces/{ws_id}",
            "DELETE /api/workspaces/{ws_id}",
        ),
        (
            "workspaces.list",
            "workspaces.save",
            "workspaces.update",
            "workspaces.rename",
            "workspaces.delete",
        ),
    ),
    Capability(
        "Default content",
        ("GET /api/defaults", "POST /api/defaults/{ref}/restore"),
        ("workflows.list_defaults", "workflows.restore_default"),
    ),
    Capability(
        # Read by an agent building a workflow (docs/ai/building-workflows.md).
        "Look up node types and check a workflow",
        ("GET /api/nodes", "POST /api/validate"),
        ("workflows.find_node_types", "workflows.describe_node_type", "workflows.check"),
    ),
    Capability("Delete a workflow", ("DELETE /api/workflows/{wf_id}",), ("workflows.delete",)),
    Capability("Lock a workflow", ("POST /api/workflows/{wf_id}/lock",), ("workflows.lock",)),
    Capability(
        "Zone state: listed and reset",
        (
            "GET /api/workflows/{wf_id}/zone-state",
            "POST /api/workflows/{wf_id}/zone-state/reset",
        ),
        ("workflows.list_zone_state", "workflows.reset_zone_state"),
    ),
    Capability(
        "Unlock a workflow",
        ("POST /api/workflows/{wf_id}/unlock",),
        why_no_node="Only the user can unlock, so workflows and agents can never undo a lock "
        "(docs/architecture/operations/how-it-works.md#the-exceptions)",
    ),
    Capability(
        "Answer the first-start notice",
        ("GET /api/notice", "POST /api/notice"),
        why_no_node="The notice is read by the person who uses JIG, before sign-in or setup, so "
        "only they answer it, never a workflow, an agent or a token "
        "(docs/architecture/operations/how-it-works.md#the-exceptions)",
    ),
    Capability(
        "The account: its state, setup, signing in and out, the password, the authenticator, "
        "recovery, sessions, API tokens, the security log",
        (
            "GET /api/account",
            "POST /api/account/setup/code",
            "POST /api/account/setup/authenticator",
            "POST /api/account/setup",
            "POST /api/account/sign-in",
            "POST /api/account/unlock",
            "POST /api/account/sign-out",
            "POST /api/account/sign-out-everywhere",
            "POST /api/account/password",
            "POST /api/account/authenticator",
            "POST /api/account/authenticator/confirm",
            "POST /api/account/recovery-codes",
            "POST /api/account/recovery-key",
            "GET /api/account/sessions",
            "DELETE /api/account/sessions/{id}",
            "GET /api/account/tokens",
            "POST /api/account/tokens",
            "DELETE /api/account/tokens/{id}",
            "GET /api/account/security-log",
        ),
        why_no_node="The account is the user's alone: a workflow that could change it could lock "
        "the user out or let someone in "
        "(docs/architecture/operations/how-it-works.md#the-exceptions)",
    ),
    Capability(
        "Rename a group, mark and edit assets",
        ("PATCH /api/workflows/{wf_id}/groups/{group_id}",),
        ("assets.mark", "assets.clear", "assets.set_metadata"),
    ),
    # A preview is kept, then the asset's metadata names it: the node does both.
    Capability(
        "Give an asset a preview picture",
        ("POST /api/previews", "POST /api/previews/upload"),
        ("assets.set_preview",),
    ),
    Capability(
        "List, add, change and remove asset libraries",
        (
            "GET /api/asset-libraries",
            "POST /api/asset-libraries",
            "PATCH /api/asset-libraries/{library_id}",
            "DELETE /api/asset-libraries/{library_id}",
        ),
        (
            "assets.list_libraries",
            "assets.add_library",
            "assets.change_library",
            "assets.remove_library",
        ),
    ),
    Capability(
        "List and dismiss the tray's notifications",
        ("GET /api/notifications", "POST /api/notifications/dismiss"),
        ("system.list_notifications", "system.dismiss_notifications"),
    ),
    Capability(
        "Append an asset from a library", ("POST /api/asset-libraries/append",), ("assets.append",)
    ),
    Capability(
        "Move a group to a new workflow",
        ("POST /api/workflows/{wf_id}/groups/{group_id}/move",),
        ("workflows.move_group",),
    ),
    # Drafting is Describe Asset, a default workflow, run over what Get Asset Content reads.
    Capability(
        "Draft an asset's description",
        ("POST /api/assets/describe",),
        ("assets.get_content", "core.group"),
    ),
    Capability("List assets", ("GET /api/assets",), ("assets.list", "assets.list_catalogues")),
    Capability(
        "List resources",
        ("GET /api/resources", "GET /api/resources/images"),
        ("assets.list_resources",),
    ),
    Capability(
        "File a resource in a catalogue",
        ("PUT /api/resources/catalogue",),
        ("assets.move_to_catalogue",),
    ),
    Capability(
        "Edit catalogues",
        (
            "POST /api/catalogues",
            "PATCH /api/catalogues/{cat_id}",
            "DELETE /api/catalogues/{cat_id}",
        ),
        (
            "assets.add_catalogue",
            "assets.rename_catalogue",
            "assets.move_catalogue",
            "assets.delete_catalogue",
        ),
    ),
    Capability(
        "Environment variables",
        (
            "GET /api/environment",
            "PUT /api/environment/{name}",
            "DELETE /api/environment/{name}",
            "POST /api/environment/{name}/reset",
        ),
        (
            "system.list_variables",
            "system.get_variable",
            "system.set_variable",
            "system.remove_variable",
            "system.reset_variable",
        ),
    ),
    Capability(
        "Which JIG is running",
        ("GET /api/health", "GET /api/system"),
        ("system.about",),
    ),
    Capability(
        "The machine's state: storage, CPU, memory and GPUs",
        ("GET /api/system/state",),
        ("system.machine_state",),
    ),
    Capability(
        "Read the log and activity",
        ("GET /api/log", "GET /api/runs/{run_id}/activity"),
        ("system.log", "system.get_activity"),
    ),
    Capability(
        "See, cancel and reorder runs",
        ("GET /api/queue", "POST /api/runs/{run_id}/cancel", "POST /api/runs/{run_id}/next"),
        ("system.list_runs", "system.cancel_run", "system.run_next"),
    ),
    Capability(
        "Automations",
        (
            "GET /api/automations",
            "GET /api/automations/{auto_id}",
            "POST /api/automations",
            "PATCH /api/automations/{auto_id}",
            "DELETE /api/automations/{auto_id}",
            "POST /api/automations/{auto_id}/run",
        ),
        (
            "automations.list",
            "automations.create",
            "automations.update",
            "automations.enable",
            "automations.delete",
            "automations.run",
        ),
    ),
    Capability(
        "Tasks",
        (
            "GET /api/tasks",
            "GET /api/tasks/{task_id}",
            "POST /api/tasks",
            "PATCH /api/tasks",
            "DELETE /api/tasks",
            "PATCH /api/tasks/{task_id}",
            "DELETE /api/tasks/{task_id}",
            "POST /api/tasks/{task_id}/run",
        ),
        (
            "tasks.list",
            "tasks.get",
            "tasks.create",
            "tasks.update",
            "tasks.update_many",
            "tasks.complete",
            "tasks.delete",
            "tasks.delete_many",
            "tasks.run",
        ),
    ),
    Capability(
        "Task lists",
        (
            "POST /api/task-lists",
            "PATCH /api/task-lists/{list_id}",
            "DELETE /api/task-lists/{list_id}",
            "POST /api/task-lists/{list_id}/sync",
        ),
        (
            "tasks.list_lists",
            "tasks.create_list",
            "tasks.update_list",
            "tasks.delete_list",
            "tasks.sync_list",
        ),
    ),
    Capability(
        "Delete everything and start over",
        ("POST /api/delete-everything",),
        why_no_node="It deletes every workflow, the one that would run it too, and every agent "
        "that could call it; only the user starts over "
        "(docs/library/sharing/defaults.md#delete-everything)",
    ),
    Capability(
        "Clear the result cache",
        ("GET /api/cache", "DELETE /api/cache"),
        ("system.clear_cache",),
    ),
    Capability(
        "Browse files and folders",
        ("GET /api/files", "GET /api/files/info"),
        ("file.load_folder", "file.info"),
    ),
    Capability(
        "Read files",
        ("GET /api/files/text", "GET /api/files/raw"),
        ("file.load",),
    ),
    Capability(
        "Hash files",
        ("GET /api/files/hash",),
        ("file.hash",),
    ),
    Capability(
        "See PDFs",
        ("GET /api/files/pdf", "GET /api/files/pdf/page"),
        ("document.pdf_info", "document.render_pdf_page"),
    ),
    Capability(
        "See Word and LibreOffice documents",
        ("GET /api/documents/html",),
        ("document.read_document", "document.convert_document"),
    ),
    Capability(
        "Edit Word and LibreOffice documents as Markdown, and write them back",
        ("GET /api/documents/left-out", "POST /api/documents/convert"),
        ("document.read_document", "document.convert_document"),
    ),
    Capability(
        "See spreadsheets",
        ("GET /api/spreadsheets/window", "GET /api/spreadsheets/filter-values"),
        ("document.read_spreadsheet", "document.spreadsheet_info"),
    ),
    Capability(
        "Make a spreadsheet",
        ("POST /api/spreadsheets",),
        ("document.write_spreadsheet",),
    ),
    Capability(
        "Change spreadsheets",
        (
            "POST /api/spreadsheets/cells",
            "POST /api/spreadsheets/sheets",
            "DELETE /api/spreadsheets/sheets",
            "POST /api/spreadsheets/insert",
            "POST /api/spreadsheets/delete",
            "POST /api/spreadsheets/sort",
            "POST /api/spreadsheets/filter",
            "POST /api/spreadsheets/import",
        ),
        (
            "document.set_cells",
            "document.add_sheet",
            "document.delete_sheet",
            "document.insert_rows",
            "document.delete_rows",
            "document.sort_cells",
            "document.filter_sheet",
            "document.import_csv",
        ),
    ),
    Capability(
        "Write text files",
        ("PUT /api/files/text",),
        ("file.save_text", "file.save_json"),
    ),
    Capability(
        "Load images",
        ("POST /api/images/load",),
        ("image.load",),
    ),
    Capability(
        "Describe images",
        ("GET /api/images/{image_id}/info",),
        ("image.info",),
    ),
    Capability(
        "Describe geometry",
        ("GET /api/geometry/info",),
        ("geometry.info",),
    ),
    Capability(
        "Describe media",
        ("GET /api/media/info",),
        ("media.info",),
    ),
    Capability(
        "Read a MIDI file's notes",
        ("GET /api/media/notes",),
        ("media.load_midi",),
    ),
    Capability(
        "Make a sequence",
        ("POST /api/sequences",),
        ("media.new_sequence",),
    ),
    Capability(
        "Read a sequence, and play or render it",
        ("GET /api/sequences/info", "GET /api/sequences/media"),
        ("media.sequence_info", "media.load_sequence"),
    ),
    Capability(
        "Export a sequence as an edit decision list",
        ("POST /api/sequences/export",),
        ("media.export_sequence",),
    ),
    Capability(
        "Change a sequence's settings",
        ("PATCH /api/sequences",),
        ("media.change_sequence",),
    ),
    Capability(
        "Edit a sequence's strips",
        (
            "POST /api/sequences/strips",
            "PATCH /api/sequences/strips",
            "POST /api/sequences/strips/remove",
            "POST /api/sequences/strips/split",
        ),
        ("media.add_strip", "media.change_strips", "media.remove_strips", "media.split_strips"),
    ),
    Capability(
        "Add, change and remove a sequence's cross-dissolves",
        (
            "POST /api/sequences/transitions",
            "PATCH /api/sequences/transitions",
            "POST /api/sequences/transitions/remove",
        ),
        ("media.add_transition", "media.change_transitions", "media.remove_transitions"),
    ),
    Capability(
        "Mark a sequence's frames",
        (
            "POST /api/sequences/markers",
            "PATCH /api/sequences/markers",
            "POST /api/sequences/markers/remove",
        ),
        ("media.add_marker", "media.change_markers", "media.remove_markers"),
    ),
    Capability(
        "Run a marker's workflow as playback passes it",
        ("POST /api/sequences/markers/run",),
        why_no_node="Playback is a way to run its workflow by hand; in a workflow, Run Workflow "
        "runs the same workflow with the same values",
    ),
    Capability(
        "Save images",
        ("POST /api/images/{image_id}/save",),
        ("image.save",),
    ),
    Capability(
        "Annotate images",
        ("GET /api/annotations", "PUT /api/annotations"),
        ("image.read_annotations", "image.write_annotations"),
    ),
    Capability(
        "Upload images",
        ("POST /api/images",),
        why_no_node="It brings in a picture's bytes from the user's computer, which a run "
        "doesn't have; Load Image reads one that's on disk",
    ),
    Capability(
        "Import images as resources",
        ("POST /api/resources/images",),
        ("library.import_image",),
    ),
    Capability(
        "Upload images as resources",
        ("POST /api/resources/images/upload",),
        why_no_node="It brings in a picture's bytes from the user's computer, which a run "
        "doesn't have; Import Image keeps one that's on disk or a reference",
    ),
    Capability(
        "Change image resources",
        ("PATCH /api/resources/images/{image_id}",),
        ("library.update_image",),
    ),
    Capability(
        "Delete image resources",
        ("DELETE /api/resources/images/{image_id}",),
        ("library.delete_image",),
    ),
    Capability(
        "Upload files",
        ("PUT /api/files/raw",),
        why_no_node="It brings in bytes from the user's computer, which a run doesn't have; "
        "Copy File or Folder brings in files that are on disk, and binary data comes with the "
        "image type",
    ),
    Capability(
        "Copy, move, rename and delete files, make folders",
        (
            "POST /api/files/copy",
            "POST /api/files/move",
            "DELETE /api/files",
            "POST /api/files/delete",
            "POST /api/files/folder",
        ),
        ("file.copy", "file.move", "file.delete", "file.make_folder"),
    ),
    Capability(
        "The trash: list it, restore from it, delete from it for good, empty it",
        (
            "GET /api/files/trash",
            "POST /api/files/trash/restore",
            "POST /api/files/trash/delete",
            "DELETE /api/files/trash",
        ),
        ("file.list_trash", "file.restore", "file.delete_from_trash", "file.empty_trash"),
    ),
    Capability(
        "Compress and extract archives, encrypt and decrypt files",
        (
            "POST /api/files/compress",
            "POST /api/files/extract",
            "POST /api/files/encrypt",
            "POST /api/files/decrypt",
        ),
        ("file.compress", "file.extract", "file.encrypt", "file.decrypt"),
    ),
    Capability(
        "List models, and the connection a value is on",
        ("GET /api/models", "GET /api/models/connection"),
        ("ai.list_models", "ai.model_connection"),
    ),
    Capability(
        "Default models",
        ("GET /api/models/defaults", "PUT /api/models/defaults/{kind}"),
        ("ai.default_models", "ai.set_default_model"),
    ),
    Capability(
        "Model profiles",
        (
            "GET /api/models/profiles",
            "POST /api/models/profiles",
            "PATCH /api/models/profiles/{profile_id}",
            "DELETE /api/models/profiles/{profile_id}",
        ),
        (
            "ai.list_model_profiles",
            "ai.create_model_profile",
            "ai.update_model_profile",
            "ai.delete_model_profile",
        ),
    ),
    Capability(
        "Dictate",
        ("POST /api/speech/dictate",),
        # Load Speech Model given Default Models' speech, then Transcribe Audio.
        ("media.transcribe_audio",),
    ),
    Capability(
        "Record a voice note",
        ("POST /api/speech/note",),
        # Save Media as M4A, then Transcribe Audio and Save Text beside it; the recording is the
        # browser's microphone, which a run doesn't have.
        ("media.save", "media.transcribe_audio", "file.save_text"),
    ),
    Capability(
        "Read aloud",
        ("POST /api/speech/speak",),
        # Load Speech Model given Default Models' voice, then Speak Text.
        ("media.speak_text",),
    ),
    Capability("Search the web", ("GET /api/web/search",), ("web.search",)),
    Capability(
        "Connections to models' services",
        (
            "GET /api/connections",
            "POST /api/connections",
            "PATCH /api/connections/{connection_id}",
            "DELETE /api/connections/{connection_id}",
            "POST /api/connections/{connection_id}/test",
        ),
        (
            "ai.list_connections",
            "ai.add_connection",
            "ai.change_connection",
            "ai.remove_connection",
            "ai.test_connection",
        ),
    ),
    Capability(
        "MCP servers",
        (
            "GET /api/mcp/servers",
            "POST /api/mcp/servers",
            "PATCH /api/mcp/servers/{server_id}",
            "DELETE /api/mcp/servers/{server_id}",
            "POST /api/mcp/servers/{server_id}/test",
            "POST /api/mcp/servers/{server_id}/sign-in",
            "POST /api/mcp/servers/{server_id}/sign-out",
        ),
        (
            "agents.list_mcp_servers",
            "agents.add_mcp_server",
            "agents.change_mcp_server",
            "agents.remove_mcp_server",
            "agents.test_mcp_server",
            "agents.sign_in_mcp_server",
            "agents.sign_out_mcp_server",
        ),
    ),
    Capability(
        "Finish signing in to an MCP server",
        ("GET /api/mcp/oauth/callback",),
        why_no_node="The server sends the user's browser back here once they've agreed on its "
        "sign-in page; consent is the user's to give, so Sign In to MCP Server gives the page "
        "and the user does the rest",
    ),
    Capability(
        "JIG as an MCP server: turned on, and what it offers",
        ("GET /api/account/mcp-server", "PATCH /api/account/mcp-server"),
        why_no_node="What other programs may do through JIG is the user's to choose, as the "
        "account is: a workflow or an agent that could change it could offer itself more "
        "(docs/ai/mcp/jig-as-a-server.md)",
    ),
    Capability(
        "MCP tools, for the tool picker",
        ("GET /api/mcp/servers/{server_id}/tools",),
        ("agents.list_mcp_tools",),
    ),
    Capability(
        "Accounts on other services",
        (
            "GET /api/accounts",
            "POST /api/accounts",
            "PATCH /api/accounts/{account_id}",
            "DELETE /api/accounts/{account_id}",
            "POST /api/accounts/{account_id}/test",
            "POST /api/accounts/{account_id}/sign-in",
        ),
        (
            "communication.list_accounts",
            "communication.add_account",
            "communication.change_account",
            "communication.remove_account",
            "communication.test_account",
            "communication.sign_in_account",
        ),
    ),
    Capability(
        "SSH keys",
        (
            "GET /api/ssh/keys",
            "POST /api/ssh/keys",
            "POST /api/ssh/keys/import",
            "GET /api/ssh/keys/{key_id}/public",
            "PATCH /api/ssh/keys/{key_id}",
            "DELETE /api/ssh/keys/{key_id}",
        ),
        (
            "system.list_ssh_keys",
            "system.create_ssh_key",
            "system.import_ssh_key",
            "system.get_public_key",
            "system.edit_ssh_key",
            "system.delete_ssh_key",
        ),
    ),
    Capability(
        "SSH key rotation",
        (
            "POST /api/ssh/keys/{key_id}/rotate",
            "POST /api/ssh/keys/{key_id}/install",
            "POST /api/ssh/keys/{key_id}/uninstall",
        ),
        (
            "system.rotate_ssh_key",
            "system.install_public_key",
            "system.remove_public_key",
        ),
    ),
    Capability(
        "SSH known hosts",
        (
            "GET /api/ssh/hosts",
            "POST /api/ssh/hosts/scan",
            "POST /api/ssh/hosts",
            "POST /api/ssh/hosts/import",
            "DELETE /api/ssh/hosts/{host}",
        ),
        (
            "system.list_known_hosts",
            "system.scan_ssh_host",
            "system.add_known_host",
            "system.import_known_hosts",
            "system.remove_known_host",
        ),
    ),
    Capability(
        "SSH host nicknames",
        (
            "GET /api/ssh/nicknames",
            "POST /api/ssh/nicknames",
            "DELETE /api/ssh/nicknames/{nickname}",
        ),
        (
            "system.list_host_nicknames",
            "system.add_host_nickname",
            "system.remove_host_nickname",
        ),
    ),
    Capability(
        "Containers, read",
        (
            "GET /api/containers/status",
            "GET /api/containers/containers",
            "GET /api/containers/images",
            "GET /api/containers/networks",
            "GET /api/containers/volumes",
            "GET /api/containers/containers/{container_id}",
            "GET /api/containers/images/{image_id:path}",
            "GET /api/containers/networks/{network_id}",
            "GET /api/containers/volumes/{name}",
            "GET /api/containers/containers/{container_id}/logs",
        ),
        (
            "system.container_status",
            "system.list_containers",
            "system.list_container_images",
            "system.list_container_networks",
            "system.list_container_volumes",
            "system.inspect_container",
            "system.inspect_container_image",
            "system.inspect_container_network",
            "system.inspect_container_volume",
            "system.read_container_logs",
        ),
    ),
    Capability(
        "Containers, managed",
        (
            "POST /api/containers/containers",
            "POST /api/containers/containers/{container_id}/start",
            "POST /api/containers/containers/{container_id}/stop",
            "POST /api/containers/containers/{container_id}/restart",
            "POST /api/containers/containers/{container_id}/pause",
            "POST /api/containers/containers/{container_id}/resume",
            "POST /api/containers/containers/{container_id}/kill",
            "POST /api/containers/containers/{container_id}/rename",
            "DELETE /api/containers/containers/{container_id}",
            "POST /api/containers/stacks/{project}/start",
            "POST /api/containers/stacks/{project}/stop",
            "POST /api/containers/pulls",
            "GET /api/containers/pulls",
            "POST /api/containers/pulls/{image:path}/stop",
            "DELETE /api/containers/images/{image_id:path}",
            "POST /api/containers/images/prune",
            "POST /api/containers/networks",
            "DELETE /api/containers/networks/{network_id}",
            "POST /api/containers/networks/{network_id}/connect",
            "POST /api/containers/networks/{network_id}/disconnect",
            "POST /api/containers/volumes",
            "DELETE /api/containers/volumes/{name}",
            "POST /api/containers/volumes/prune",
        ),
        # Pull Container Image starts a pull and waits for it; stopping one is waiting less, as
        # with Pull Model, and the pulls going are the editor's view of them.
        (
            "system.create_container",
            "system.start_container",
            "system.stop_container",
            "system.restart_container",
            "system.pause_container",
            "system.resume_container",
            "system.kill_container",
            "system.rename_container",
            "system.remove_container",
            "system.start_stack",
            "system.stop_stack",
            "system.pull_container_image",
            "system.remove_container_image",
            "system.prune_container_images",
            "system.create_container_network",
            "system.remove_container_network",
            "system.connect_container_network",
            "system.disconnect_container_network",
            "system.create_container_volume",
            "system.remove_container_volume",
            "system.prune_container_volumes",
        ),
    ),
    Capability(
        "Calendars",
        (
            "GET /api/calendars",
            "POST /api/calendars",
            "PATCH /api/calendars/{calendar_id}",
            "DELETE /api/calendars/{calendar_id}",
            "POST /api/calendars/{calendar_id}/sync",
        ),
        (
            "communication.list_calendars",
            "communication.create_calendar",
            "communication.update_calendar",
            "communication.delete_calendar",
            "communication.sync_calendar",
        ),
    ),
    Capability(
        "A calendar's iCalendar file",
        (
            "POST /api/calendars/{calendar_id}/import",
            "POST /api/calendars/{calendar_id}/export",
            "GET /api/calendars/{calendar_id}/ics",
        ),
        ("communication.import_calendar", "communication.export_calendar"),
    ),
    Capability(
        "Events",
        (
            "GET /api/calendar-events",
            "POST /api/calendar-events",
            "GET /api/calendar-events/{event_id:path}",
            "GET /api/calendar-events/{event_id:path}/page",
            "PATCH /api/calendar-events/{event_id:path}",
            "DELETE /api/calendar-events/{event_id:path}",
        ),
        (
            "communication.list_events",
            "communication.get_event",
            "communication.create_event",
            "communication.update_event",
            "communication.delete_event",
        ),
    ),
    Capability("Agenda", ("GET /api/agenda",), ("communication.agenda",)),
    Capability(
        "Address books",
        (
            "GET /api/address-books",
            "POST /api/address-books",
            "PATCH /api/address-books/{book_id}",
            "DELETE /api/address-books/{book_id}",
            "POST /api/address-books/{book_id}/sync",
        ),
        (
            "communication.list_address_books",
            "communication.create_address_book",
            "communication.update_address_book",
            "communication.delete_address_book",
            "communication.sync_address_book",
        ),
    ),
    Capability(
        "An address book's vCard file",
        (
            "POST /api/address-books/{book_id}/import",
            "POST /api/address-books/{book_id}/export",
            "GET /api/address-books/{book_id}/vcf",
            "POST /api/contacts/export",
        ),
        ("communication.import_contacts", "communication.export_contacts"),
    ),
    Capability(
        "Contacts",
        (
            "GET /api/contacts",
            # Find Contacts' order alone, its contacts by id, and their email addresses: what
            # the Contacts editor lists and Mail names (docs/editors/contacts.md#at-scale).
            "GET /api/contact-order",
            "GET /api/contacts-by-id",
            "GET /api/contact-addresses",
            "POST /api/contacts",
            "GET /api/contacts/{contact_id:path}",
            "GET /api/contact-photos/{contact_id:path}",
            "PATCH /api/contacts/{contact_id:path}",
            "DELETE /api/contacts/{contact_id:path}",
            "POST /api/contacts/delete",
            "POST /api/contacts/move",
            "POST /api/contacts/restore",
        ),
        (
            "communication.find_contacts",
            "communication.get_contact",
            "communication.create_contact",
            "communication.update_contact",
            "communication.delete_contact",
            "communication.delete_contacts",
            "communication.move_contacts",
            "communication.restore_contacts",
        ),
    ),
    Capability(
        "Mail folders",
        (
            "GET /api/mail-folders",
            "POST /api/mail-folders",
            "POST /api/mail-folders/rename",
            "POST /api/mail-folders/delete",
            "POST /api/mail-folders/sync",
        ),
        (
            "communication.list_folders",
            "communication.create_folder",
            "communication.rename_folder",
            "communication.delete_folder",
            "communication.sync_mail",
        ),
    ),
    Capability(
        "Mail",
        (
            "GET /api/mail",
            "GET /api/mail/{message_id}",
            "GET /api/mail/{message_id}/page",
            "POST /api/mail/update",
            "POST /api/mail/delete",
            "POST /api/mail/{message_id}/attachments",
            "POST /api/mail/send",
            "POST /api/mail/draft",
        ),
        (
            "communication.find_messages",
            "communication.get_message",
            "communication.update_messages",
            "communication.delete_messages",
            "communication.save_attachments",
            "communication.send_mail",
            "communication.save_draft",
        ),
    ),
    Capability(
        "Contacts' groups",
        (
            "POST /api/contact-groups",
            "POST /api/contact-groups/rename",
            "POST /api/contact-groups/delete",
        ),
        (
            "communication.group_contacts",
            "communication.rename_group",
            "communication.delete_group",
        ),
    ),
    Capability(
        "Finish signing in to an account",
        ("GET /api/accounts/oauth/callback",),
        why_no_node="The service sends the user's browser back here once they've agreed on its "
        "consent page; consent is the user's to give, so Sign In to Account gives the page and "
        "the user does the rest",
    ),
    Capability(
        "Loaded models, and a model's details and memory",
        ("GET /api/models/loaded", "GET /api/models/info"),
        ("ai.loaded_models", "ai.model_info"),
    ),
    Capability(
        "Load and unload a model",
        ("POST /api/models/load", "POST /api/models/unload"),
        ("ai.load_model", "ai.unload_model"),
    ),
    Capability(
        "JIG's own runtime",
        (
            "GET /api/runtimes",
            "POST /api/runtimes/{runtime}/install",
            "POST /api/runtimes/{runtime}/cancel",
            "DELETE /api/runtimes/{runtime}",
        ),
        # Stopping an install is waiting less: a run stopped while Install Runtime waits leaves
        # the install going, as the UI's does.
        ("ai.runtimes", "ai.install_runtime", "ai.remove_runtime"),
    ),
    Capability(
        "An image model file's details",
        ("GET /api/store/images/info",),
        ("image.model_info",),
    ),
    Capability(
        "JIG's own models: listing, adding and deleting",
        (
            "GET /api/store",
            "GET /api/store/browse",
            "POST /api/store/downloads",
            "POST /api/store/downloads/{name:path}/resume",
            "POST /api/store/downloads/{name:path}/stop",
            "DELETE /api/store/downloads/{name:path}",
            "POST /api/store/import",
            "PUT /api/store/upload",
            "DELETE /api/store/models/{name:path}",
            "GET /api/store/models/{name}/settings",
            "PATCH /api/store/models/{name}/settings",
            "PUT /api/store/notes",
        ),
        # List Models on JIG's connection lists them. Pull Model resumes a download as it starts
        # one, and stopping one is waiting less, as with Install Runtime; an upload comes from
        # another computer, which a workflow reaches through the files folder (Import Model).
        # Pull Model converts a language model in safetensors as Add Model does, but never runs
        # its own code: only the user allows that, after a warning
        # (docs/ai/models/converting.md#its-own-code).
        (
            "ai.model_files",
            "ai.pull_model",
            "ai.discard_download",
            "ai.import_model",
            "ai.convert_model",
            "ai.delete_model",
            "ai.model_settings",
            "ai.set_model_settings",
            "ai.set_model_notes",
        ),
    ),
    Capability(
        "Database tables",
        (
            "GET /api/database",
            "POST /api/database/tables",
            "DELETE /api/database/tables/{table}",
        ),
        ("database.list_tables", "database.create_table", "database.delete_table"),
    ),
    Capability(
        "Database records",
        (
            "POST /api/database/list",
            "GET /api/database/record",
            "POST /api/database/records",
            "PATCH /api/database/record",
            "PUT /api/database/record",
            "DELETE /api/database/record",
        ),
        (
            "database.list_records",
            "database.get_record",
            "database.create_record",
            "database.update_record",
            "database.replace_record",
            "database.delete_record",
        ),
    ),
    Capability(
        "Database edges",
        (
            "POST /api/database/relate",
            "POST /api/database/unrelate",
            "POST /api/database/related",
        ),
        ("database.relate", "database.unrelate", "database.get_related"),
    ),
    Capability(
        "Search, query and change the database with SurrealQL",
        ("POST /api/database/search", "POST /api/database/query", "POST /api/database/execute"),
        ("database.search", "database.query", "database.execute"),
    ),
    Capability(
        "Export and import the database",
        ("POST /api/database/export", "POST /api/database/import"),
        ("database.export", "database.import"),
    ),
    Capability(
        "Agents",
        (
            "GET /api/agents",
            "GET /api/agents/{agent_id}",
            "POST /api/agents",
            "PATCH /api/agents/{agent_id}",
            "DELETE /api/agents/{agent_id}",
        ),
        ("agents.list", "agents.create", "agents.update", "agents.delete"),
    ),
    Capability(
        "Agent pictures",
        ("PUT /api/agents/{agent_id}/pictures/{slot}",),
        ("agents.set_picture",),
    ),
    Capability(
        "What an agent sends with every call",
        ("GET /api/agents/{agent_id}/size",),
        ("agents.size",),
    ),
    Capability(
        "Dashboards",
        (
            "GET /api/dashboards",
            "GET /api/dashboards/{dashboard_id}",
            "POST /api/dashboards",
            "PATCH /api/dashboards/{dashboard_id}",
            "DELETE /api/dashboards/{dashboard_id}",
        ),
        (
            "dashboards.list",
            "dashboards.get",
            "dashboards.create",
            "dashboards.update",
            "dashboards.delete",
        ),
    ),
    Capability(
        "Check a dashboard's wires",
        ("GET /api/dashboards/{dashboard_id}/wires",),
        ("dashboards.check_wires",),
    ),
    Capability(
        "Dashboard pictures",
        ("PUT /api/dashboards/{dashboard_id}/picture",),
        ("dashboards.set_picture",),
    ),
    Capability(
        "Keep an area widget's editor",
        ("PUT /api/dashboards/{dashboard_id}/placements/{placement_id}/area",),
        why_no_node="It's the editor's view state, saved as it changes, as the layout is; "
        "Update Dashboard sets a placement's area with the rest of it",
    ),
    Capability(
        "Run a dashboard's workflow form",
        ("POST /api/dashboards/{dashboard_id}/placements/{placement_id}/run",),
        why_no_node="A form is a way to run its workflow by hand; in a workflow, Run Workflow "
        "runs the same workflow with the same values",
    ),
    Capability(
        "Layouts",
        (
            "GET /api/layouts",
            "GET /api/layouts/{layout_id}",
            "POST /api/layouts",
            "PATCH /api/layouts/{layout_id}",
            "DELETE /api/layouts/{layout_id}",
        ),
        ("layouts.list", "layouts.get", "layouts.create", "layouts.update", "layouts.delete"),
    ),
    Capability(
        "Rename a List parameter's Item Field, and the values given it",
        ("POST /api/layouts/{layout_id}/item-fields/rename",),
        ("layouts.rename_item_field",),
    ),
    Capability(
        "Rename a Web Template's parameter, and its field in the posts drawn in it",
        ("POST /api/layouts/{layout_id}/post-fields/rename",),
        ("sites.rename_post_field",),
    ),
    Capability(
        "How many posts renaming a Web Template's parameter would rename its field in",
        ("GET /api/layouts/{layout_id}/post-fields/rename",),
        why_no_node="It's the Layout Editor's question before it renames; Rename Post Field's "
        "outputs say what it renamed and what it left",
    ),
    Capability(
        "Themes",
        (
            "GET /api/themes",
            "GET /api/themes/{theme_id}",
            "POST /api/themes",
            "PATCH /api/themes/{theme_id}",
            "DELETE /api/themes/{theme_id}",
        ),
        ("themes.list", "themes.get", "themes.create", "themes.update", "themes.delete"),
    ),
    Capability(
        "Fonts",
        (
            "GET /api/fonts",
            "GET /api/fonts/{font_id}",
            "POST /api/fonts",
            "PATCH /api/fonts/{font_id}",
            "DELETE /api/fonts/{font_id}/files/{name}",
            "DELETE /api/fonts/{font_id}",
        ),
        (
            "fonts.list",
            "fonts.get",
            "fonts.add",
            "fonts.update",
            "fonts.remove_file",
            "fonts.delete",
        ),
    ),
    Capability(
        "Upload fonts",
        ("POST /api/fonts/upload",),
        why_no_node="It brings in a font file's bytes from the user's computer, which a run "
        "doesn't have; Add Font adds one that's on disk",
    ),
    Capability(
        "Projects and collections",
        (
            "GET /api/projects",
            "GET /api/projects/{project_id}",
            "POST /api/projects",
            "PATCH /api/projects/{project_id}",
            "DELETE /api/projects/{project_id}",
        ),
        (
            "projects.list",
            "projects.get",
            "projects.create",
            "projects.update",
            "projects.delete",
        ),
    ),
    Capability(
        "What's in a project or collection",
        (
            "GET /api/projects/{project_id}/items",
            "POST /api/projects/{project_id}/items",
            "POST /api/projects/{project_id}/items/remove",
        ),
        ("projects.list_items", "projects.add", "projects.remove"),
    ),
    Capability("Find anything", ("GET /api/search",), ("library.find_anything",)),
    Capability(
        "Read JIG's docs", ("GET /api/docs/map", "GET /api/docs/page"), ("docs.list", "docs.read")
    ),
    Capability("Search JIG's docs", ("GET /api/docs/search",), ("docs.search",)),
    Capability("Show something in the window", ("POST /api/show",), ("system.show",)),
    Capability("Notify the user", ("POST /api/notifications",), ("system.notify",)),
    Capability("Play a sound in the window", ("POST /api/sounds/play",), ("system.play_sound",)),
    Capability("Play Media in the window", ("POST /api/media/play",), ("system.play_media",)),
    Capability(
        "Run the data source of a widget in a chat",
        (
            "POST /api/chats/{chat_id}/messages/{message_id}/widgets/{widget_id}"
            "/sources/{source}/run",
        ),
        why_no_node="A data source is a way to show its workflow's results; in a workflow, Run "
        "Workflow runs the same workflow with the same values",
    ),
    Capability(
        "Keep a chat's widget",
        ("POST /api/chats/{chat_id}/messages/{message_id}/widgets/{widget_id}/keep",),
        ("chats.keep_widget",),
    ),
    Capability(
        "Render a layout to a PDF or pictures",
        ("POST /api/layouts/{layout_id}/render",),
        ("layouts.render",),
    ),
    Capability(
        "List, make, change and delete sites",
        (
            "GET /api/sites",
            "GET /api/sites/{site_id}",
            "POST /api/sites",
            "PATCH /api/sites/{site_id}",
            "DELETE /api/sites/{site_id}",
        ),
        ("sites.list", "sites.get", "sites.create", "sites.update", "sites.delete"),
    ),
    Capability(
        "Publish, unpublish and move a site's pages",
        (
            "POST /api/sites/{site_id}/pages",
            "POST /api/sites/{site_id}/pages/unpublish",
            "POST /api/sites/{site_id}/pages/move",
        ),
        ("sites.publish", "sites.unpublish", "sites.move"),
    ),
    Capability(
        "Make a Page in a site, a draft there, and set the site a Page belongs to",
        ("POST /api/sites/{site_id}/pages/new", "POST /api/sites/page-site"),
        ("sites.new_page", "sites.page_site"),
    ),
    Capability(
        "Set a Page's parent Page, moving it under the parent's address",
        ("POST /api/sites/{site_id}/pages/parent",),
        ("sites.page_parent",),
    ),
    Capability(
        "Make a translation of a site's Page or post, and set one's language and original",
        (
            "POST /api/sites/{site_id}/translations/new",
            "POST /api/sites/{site_id}/translations/set",
        ),
        ("sites.new_translation", "sites.set_translation"),
    ),
    Capability(
        "Set the Order a site's Pages are listed in",
        ("POST /api/sites/{site_id}/pages/order",),
        ("sites.page_order",),
    ),
    Capability(
        "Rename a tag in a site's posts",
        ("POST /api/sites/{site_id}/tags/rename",),
        ("sites.rename_tag",),
    ),
    Capability(
        "Delete a tag from a site's posts",
        ("POST /api/sites/{site_id}/tags/delete",),
        ("sites.delete_tag",),
    ),
    Capability(
        "List the posts a Posts list shows: published, or drafts and scheduled ones too",
        ("GET /api/sites/{site_id}/posts/listed",),
        ("sites.published_posts",),
    ),
    Capability(
        "A published picture, for drawing a list that shows it",
        ("GET /api/site-assets/{name}",),
        why_no_node="It's what a page's <img> reads while it's drawn: a workflow has the "
        "picture as the record names it, and a published list gives its address in the site",
    ),
    Capability(
        "Make a site's page public or unlisted, and publish its pages again",
        ("POST /api/sites/{site_id}/pages/visibility", "POST /api/sites/{site_id}/pages/again"),
        ("sites.visibility", "sites.again"),
    ),
    Capability(
        "The fields a post's template asks for, for the Sites editor's sidebar",
        ("GET /api/sites/{site_id}/posts/fields",),
        why_no_node="It says which fields a form shows; a workflow reads the template's "
        "parameters with Read Layout, and writes a post's fields with Update Record",
    ),
    Capability(
        "List, publish, schedule, unpublish and move a site's posts",
        (
            "GET /api/sites/{site_id}/posts",
            "POST /api/sites/{site_id}/posts/publish",
            "POST /api/sites/{site_id}/posts/schedule",
            "POST /api/sites/{site_id}/posts/unpublish",
            "POST /api/sites/{site_id}/posts/move",
        ),
        (
            "sites.list_posts",
            "sites.publish_post",
            "sites.schedule_post",
            "sites.unpublish_post",
            "sites.move_post",
        ),
    ),
    Capability(
        "Run a layout's data source",
        ("POST /api/layouts/{layout_id}/sources/{source_id}/run",),
        why_no_node="A data source is a way to show its workflow's results; in a workflow, Run "
        "Workflow runs the same workflow with the same values",
    ),
    Capability(
        "Skills",
        (
            "GET /api/skills/{skill_id}",
            "POST /api/skills",
            "PATCH /api/skills/{skill_id}",
            "DELETE /api/skills/{skill_id}",
        ),
        (
            "agents.list_skills",
            "agents.get_skill",
            "agents.create_skill",
            "agents.update_skill",
            "agents.delete_skill",
        ),
    ),
    Capability(
        "Prompts",
        (
            "GET /api/prompts/{prompt_id}",
            "POST /api/prompts",
            "PATCH /api/prompts/{prompt_id}",
            "DELETE /api/prompts/{prompt_id}",
            "POST /api/prompts/{prompt_id}/fill",
        ),
        (
            "prompts.list",
            "prompts.get",
            "prompts.create",
            "prompts.update",
            "prompts.delete",
            "prompts.fill",
        ),
    ),
    Capability(
        "Answer an agent's question about a tool call",
        ("GET /api/approvals", "POST /api/approvals/{approval_id}"),
        why_no_node="Approval is the user's answer to a model's choice; a workflow answering it "
        "would let agents approve themselves (docs/ai/tools/approving.md)",
    ),
    Capability(
        "Chats",
        (
            "GET /api/chats",
            "GET /api/chats/search",
            "GET /api/chats/{chat_id}",
            "GET /api/chats/{chat_id}/markdown",
            "POST /api/chats",
            "PATCH /api/chats/{chat_id}",
            "DELETE /api/chats/{chat_id}",
            "POST /api/chats/{chat_id}/messages",
            "POST /api/chats/{chat_id}/widgets",
        ),
        (
            "chats.list",
            "chats.search",
            "chats.get",
            "chats.new",
            "chats.update",
            "chats.delete",
            "chats.append",
            "chats.show_widget",
            "chats.clear_temporary",
            "chats.clear_old_branches",
        ),
    ),
    Capability(
        "Chat pictures",
        ("PUT /api/chats/{chat_id}/picture",),
        ("chats.set_picture",),
    ),
    Capability(
        "Chat folders",
        (
            "GET /api/chat-folders",
            "POST /api/chat-folders",
            "PATCH /api/chat-folders/{folder_id}",
            "DELETE /api/chat-folders/{folder_id}",
        ),
        (
            "chats.folders",
            "chats.new_folder",
            "chats.update_folder",
            "chats.delete_folder",
            "chats.move",
        ),
    ),
    Capability(
        "Talk to an agent",
        (
            "POST /api/chats/{chat_id}/send",
            "POST /api/chats/{chat_id}/messages/{message_id}/widgets/{widget_id}/answer",
            "POST /api/chats/{chat_id}/regenerate",
            "POST /api/chats/{chat_id}/stop",
        ),
        ("chats.send_to_agent", "system.cancel_run"),
    ),
    Capability(
        "Run commands",
        ("GET /api/terminals", "POST /api/terminals", "DELETE /api/terminals/{term_id}"),
        ("system.run_command",),
    ),
    # A console is interactive, as a terminal is; a command run to its end is the node, which
    # the Run tab starts in the background, stopping one being the node's run cancelled.
    Capability(
        "Run commands in containers",
        (
            "POST /api/containers/containers/{container_id}/console",
            "POST /api/containers/containers/{container_id}/runs",
            "POST /api/containers/runs/{run_id}/stop",
        ),
        ("system.run_in_container",),
    ),
)

# Endpoints that serve the editor rather than reading or changing the user's data.
NOT_OPERATIONS: dict[str, str] = {
    "GET /api/suggest/{source}": "Values a text field offers, each source listing what a node "
    "lists too",
    "POST /api/documents/screenplay": "Pages the screenplay being edited, for Reading",
    "POST /api/links": "Fills in linked groups for the graph being edited",
    "DELETE /api/log": "Empties Info's view; the log files keep everything",
    "DELETE /api/queue": "Empties the queue's list of finished runs",
    "POST /api/import/upload": "A file dropped on the window, kept to inspect and import; the "
    "nodes import a file by its path",
    "DELETE /api/import/upload/{upload}": "Lets go of a dropped file when the Import dialog closes",
    "POST /api/database/retry": "Try Again: installs JIG's own database server now rather "
    "than after a wait, which the next database call does anyway",
    "GET /api/print": "What the print page or the publish page draws, for Render Layout's and "
    "Publish Page's own browser",
    "POST /api/media/playback": "Media made playable in the browser, a proxy in the cache; Save "
    "Media is how a workflow writes Media",
    "GET /api/media/proxies/{proxy_id}": "A proxy's bytes, to play it",
    "GET /api/geometry": "A geometry, or a material on the preview sphere, as binary glTF, for "
    "the 3D Viewer to draw; Save Geometry and Save Material are how a workflow writes them",
    "GET /api/geometry/thumbnail": "A 3D file's thumbnail the editor drew, in the cache; Load "
    "Geometry is how a workflow reads the file",
    "PUT /api/geometry/thumbnail": "Keeps a thumbnail the editor drew of a 3D file, in the cache",
    "GET /api/media/peaks": "A sound's peaks in the cache, to draw its waveform; Media Info "
    "and the Media nodes are how a workflow reads a file's sound",
    "GET /api/media/thumbnail": "A video's frame drawn small for a thumbnail, not kept; Extract "
    "Frames gives a workflow its frames",
    "GET /api/media/frame": "A strip's frame drawn small in the cache, for its thumbnails; "
    "Extract Frames gives a workflow its frames",
    "GET /api/media/synth": "A MIDI strip's notes played by the synth into the cache, for the "
    "Video Sequencer to play; Load MIDI and Render Notes give a workflow them",
    "GET /api/layout": "View state",
    "PUT /api/layout": "View state",
    "GET /api/layout/startup": "View state: what the window falls back to when "
    "its saved layout can't be used",
    "POST /api/layout/set-aside": "View state: keeps a copy of a layout before the "
    "window writes another",
    "GET /api/logs": "Where the log files are and how big",
    "GET /api/files/places": "Where the files folder, home and the drives are",
    "GET /api/files/archives": "The formats Compress makes and the names Extract opens, which "
    "the nodes list",
    "GET /api/files/encodings": "The encodings texts are read and saved in, which the file "
    "nodes list",
    "POST /api/tools": "Describes a set of tools for the tool picker",
    "GET /api/agents/{agent_id}/pictures/{name}": "A picture's bytes, to show it; nodes get its "
    "file name from the agent",
    "GET /api/fonts/{font_id}/files/{name}": "A font file's bytes, for the browser to draw "
    "with; nodes name a font by its family",
    "GET /api/dashboards/{dashboard_id}/pictures/{name}": "A picture's bytes, to show it; nodes "
    "get its file name from the dashboard",
    "GET /api/chats/{chat_id}/pictures/{name}": "A picture's bytes, to show it; nodes get its "
    "file name from the chat",
    "POST /api/backgrounds": "View state: a picture for the layout to show behind editors, "
    "copied in for it as the layout is saved",
    "GET /api/backgrounds/{name}": "A picture's bytes, to show it behind an editor",
    "GET /api/sign-in/background": "View state: the sign-in screen's background, read from "
    "the layout before signing in",
    "GET /api/sign-in/background/picture": "The sign-in screen's picture's bytes, to show it",
    "GET /api/previews/{name}": "An asset's preview's bytes, to show it; nodes get its file "
    "name from the asset's metadata",
    "GET /api/asset-libraries/{library_id}/previews/{name}": "A library asset's preview's "
    "bytes, to show it; nodes get its name from List Asset Libraries",
    "GET /api/images/{image_id}": "An image's bytes, or a thumbnail of it, to show it; nodes "
    "pass its reference",
    "GET /api/images/{image_id}/pixels": "An EXR's values as half floats, for the Image "
    "Viewer's Sample; nodes pass its reference",
    "GET /api/resources/images/{image_id}/thumbnail": "A small copy of an image resource, to "
    "show it on a tile; nodes pass its reference",
}
