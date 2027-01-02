"""Operations: everything that reads or changes the user's data, implemented once
(docs/architecture/operations/README.md).

The API's endpoints and the operation nodes are thin adapters over `Operations`, so the UI and
workflows do the same thing the same way. The domain modules (`storage.py`, `library.py`,
`environment.py`) hold the logic; an operation calls them and then does what every change needs:

- records it in the log, with its **cause**: the user, or the run and node that called it
  (docs/architecture/logging.md#activity-records);
- announces it to the editors (`changed` events on `/api/events`), so views refresh whoever made
  the change (docs/architecture/operations/how-it-works.md#keeping-views-current).

`PARITY` lists each capability with its endpoints and nodes; a test keeps it complete.
"""

from __future__ import annotations

from .. import references
from ..context import PLACE
from .accounts import AccountOps
from .address_books import AddressBookOps
from .agenda import AgendaOps
from .agent_sends import AgentSendOps
from .ai import AgentOps
from .annotations import AnnotationOps
from .approvals import ApprovalOps
from .archives import ArchiveOps
from .asset_libraries import AssetLibraryOps
from .assets import AssetOps
from .attachments import AttachmentOps
from .automation import AutomationOps
from .backgrounds import BackgroundOps
from .base import (
    CLIENT,
    Cause,
    Failed,
    Invalid,
    Locked,
    NotFound,
    Taken,
    Unavailable,
    Unsent,
    WrongPassphrase,
    WrongType,
    describe,
    user,
)
from .board_runs import BoardRunOps
from .boards import BoardOps
from .caldav import CalDavOps
from .calendar_backups import CalendarBackupOps
from .calendars import CalendarOps
from .carddav import CardDavOps
from .chat_chunks import ChatChunkOps
from .chat_widgets import ChatWidgetOps
from .clashes import ClashOps
from .connections import ConnectionOps
from .contact_backups import ContactBackupOps
from .contact_batches import ContactBatchOps
from .contact_files import ContactFileOps
from .contact_groups import ContactGroupOps
from .contacts import ContactOps
from .container_actions import ContainerActionOps
from .container_exec import ContainerExecOps
from .container_images import ContainerImageOps
from .container_logs import ContainerLogOps
from .container_runs import ContainerRunOps
from .container_watch import ContainerWatchOps
from .containers import ContainerOps
from .context import ContextOps
from .controlnets import ControlNetOps
from .conversations import ChatOps
from .converting import ConvertOps
from .database import DatabaseOps
from .defaults import DefaultOps
from .depth import DepthOps
from .describing import DescribeOps
from .doc_search import DocSearchOps
from .docs import DocOps
from .document_writing import DocumentWriteOps
from .documents import DocumentOps
from .downloads import DownloadOps
from .errors import Changed, ForGood, HostKeyChanged, SignerChanged, Unconfirmed, UntrustedLibrary
from .events import EventOps
from .exports import ExportOps
from .faces import FaceOps
from .file_triggers import FileTriggerOps
from .files import FileOps
from .finding import FindOps
from .fonts import FontOps
from .generating import GenerateOps
from .geometry import GeometryOps
from .git import GitOps
from .host_nicknames import HostNicknameOps
from .image_edits import ImageEditOps
from .image_packages import ImagePackageOps
from .image_resources import ImageResourceOps
from .images import ImageOps
from .import_backups import ImportBackupOps
from .import_documents import ImportDocumentOps
from .import_list import ImportListOps
from .imports import ImportOps
from .item_fields import ItemFieldOps
from .known_hosts import KnownHostOps
from .layout_filling import FillOps
from .layouts import LayoutOps
from .likeness import LikenessOps
from .linking import LinkOps
from .mail import MailOps
from .mail_changes import MailChangeOps
from .mail_folders import MailFolderOps
from .mail_jmap import MailJmapOps
from .mail_sending import MailSendOps
from .mail_sync import MailSyncOps
from .mail_triggers import MailTriggerOps
from .marker_runs import MarkerRunOps
from .materials import MaterialOps
from .mcp import McpOps, trust_mcp_server
from .mcp_calls import McpCallOps
from .mcp_serving import McpServingOps
from .mcp_sign_in import McpSignInOps
from .meta import own_meta
from .model_profiles import ModelProfileOps
from .models import ModelOps
from .music import MusicOps
from .node_sources import NodeSourceOps
from .node_types import NodeTypeOps
from .notes import NoteOps
from .notifications import NotificationOps
from .notifying import NotifyOps
from .outgoing import OutgoingOps, set_limits
from .outlook import OutlookOps
from .package_inspect import PackageInspectOps
from .packages import PackageOps
from .parity import NOT_OPERATIONS, PARITY, Capability
from .pdf_edits import PdfEditOps
from .pdfs import PdfOps
from .playing import PlayMediaOps
from .preprocess import PreprocessOps
from .previews import PreviewOps
from .project_backups import ProjectBackupOps
from .project_settings import ProjectSettingsOps
from .projects import ProjectOps
from .prompt_checks import PromptCheckOps
from .prompts import PromptOps
from .proxies import ProxyOps
from .reminders import ReminderOps
from .rendering import RenderOps
from .reset import ResetOps
from .retired import RetiredOps
from .running import RunOps
from .runtimes import RuntimeOps
from .script_packages import ScriptPackageOps
from .segments import SegmentOps
from .sequence_lists import SequenceListOps
from .sequences import SequenceOps
from .shapes import ShapeOps
from .showing import ShowOps
from .signing import SigningOps, download_signed, export_signed, trust_signer
from .site_parts import SitePartOps
from .skills import SkillOps
from .speech import SpeechOps
from .spreadsheet_edits import SpreadsheetEditOps
from .spreadsheets import SpreadsheetOps
from .ssh_agent import SshAgentOps
from .ssh_keys import SshKeyOps
from .ssh_rotation import SshRotationOps
from .synth import SynthOps
from .system import SystemOps
from .targets import TargetOps
from .task_batches import TaskBatchOps
from .task_notes import TaskNoteOps
from .task_sync import TaskSyncOps
from .task_taking import TaskTakingOps
from .tasks import TaskOps
from .themes import ThemeOps
from .tool_calls import ToolCallOps
from .tools import ToolOps
from .trash import TrashOps
from .turns import TurnOps
from .untrusted import UntrustedOps
from .untrusted_places import UntrustedPlaceOps
from .update_clashes import UpdateClashOps
from .updates import UpdateOps
from .uploads import UploadOps
from .upscaling import UpscaleOps
from .vace import VaceOps
from .vision import VisionOps
from .watching import WatchOps
from .workflows import WorkflowOps, unlock_workflow
from .workspaces import WorkspaceOps
from .zone_state import ZoneStateOps


class Operations(
    WorkflowOps,
    NodeTypeOps,
    AssetOps,
    AssetLibraryOps,
    DescribeOps,
    PreviewOps,
    RunOps,
    TargetOps,
    AutomationOps,
    TaskOps,
    TaskBatchOps,
    TaskNoteOps,
    TaskSyncOps,
    TaskTakingOps,
    PackageOps,
    PackageInspectOps,
    ClashOps,
    ExportOps,
    ImportOps,
    ImportBackupOps,
    ImportDocumentOps,
    ImportListOps,
    UpdateOps,
    UpdateClashOps,
    UploadOps,
    DefaultOps,
    ResetOps,
    RetiredOps,
    SystemOps,
    FileOps,
    WatchOps,
    FileTriggerOps,
    ArchiveOps,
    TrashOps,
    ConnectionOps,
    AccountOps,
    SshKeyOps,
    SigningOps,
    SshRotationOps,
    SshAgentOps,
    KnownHostOps,
    HostNicknameOps,
    ContainerActionOps,
    ContainerRunOps,
    ContainerExecOps,
    ContainerWatchOps,
    ContainerLogOps,
    ContainerImageOps,
    ContainerOps,
    CalendarOps,
    CalDavOps,
    EventOps,
    AgendaOps,
    AddressBookOps,
    ContactBatchOps,
    ContactFileOps,
    ContactOps,
    ContactGroupOps,
    CardDavOps,
    OutlookOps,
    MailOps,
    MailChangeOps,
    MailFolderOps,
    MailJmapOps,
    MailSendOps,
    MailTriggerOps,
    MailSyncOps,
    ReminderOps,
    NotificationOps,
    PlayMediaOps,
    NotifyOps,
    ModelOps,
    RuntimeOps,
    ConvertOps,
    DownloadOps,
    DatabaseOps,
    GitOps,
    McpOps,
    ModelProfileOps,
    McpCallOps,
    McpSignInOps,
    McpServingOps,
    ProxyOps,
    SequenceOps,
    NoteOps,
    SynthOps,
    GeometryOps,
    MaterialOps,
    SequenceListOps,
    MarkerRunOps,
    ImageOps,
    ImageEditOps,
    AnnotationOps,
    PdfOps,
    PdfEditOps,
    DocumentOps,
    DocumentWriteOps,
    SpreadsheetOps,
    SpreadsheetEditOps,
    ImageResourceOps,
    ImagePackageOps,
    ScriptPackageOps,
    GenerateOps,
    ControlNetOps,
    VaceOps,
    PromptCheckOps,
    UpscaleOps,
    FaceOps,
    DepthOps,
    PreprocessOps,
    BackgroundOps,
    SegmentOps,
    SpeechOps,
    MusicOps,
    ShapeOps,
    VisionOps,
    AttachmentOps,
    ContextOps,
    AgentOps,
    ToolOps,
    ToolCallOps,
    ApprovalOps,
    LikenessOps,
    UntrustedOps,
    UntrustedPlaceOps,
    OutgoingOps,
    SkillOps,
    PromptOps,
    ChatOps,
    LinkOps,
    ZoneStateOps,
    ChatWidgetOps,
    TurnOps,
    AgentSendOps,
    ChatChunkOps,
    BoardOps,
    BoardRunOps,
    LayoutOps,
    ItemFieldOps,
    NodeSourceOps,
    WorkspaceOps,
    ThemeOps,
    FontOps,
    RenderOps,
    SitePartOps,
    FillOps,
    ProjectOps,
    ProjectSettingsOps,
    ShowOps,
    FindOps,
    DocOps,
    DocSearchOps,
    ProjectBackupOps,
    CalendarBackupOps,
    ContactBackupOps,
):
    """Every operation, one object to its callers: the endpoints, nodes (`ctx.ops`) and
    tests. Each base class is a domain's operations, in the module named for it."""

    def kept_size(self, ref: str) -> int:
        """The size of the file a reference (`<kind>:<id>`) names in the cache, 0 for one it
        doesn't keep: what the result cache counts for an entry naming it
        (docs/graph/execution/caching-and-live-runs.md#caching). Here, where every kind's folder
        is."""
        kind, _, found = ref.partition(":")
        kept: dict[str, references.Kept] = {
            "image": self.images,
            "media": self.recipes,
            "tensor": self.tensors,
            "geometry": self.geometries,
            "material": self.materials,
        }
        return kept[kind].size(found) if kind in kept else 0


__all__ = [
    "CLIENT",
    "PLACE",
    "NOT_OPERATIONS",
    "PARITY",
    "Capability",
    "Cause",
    "Failed",
    "Changed",
    "ForGood",
    "HostKeyChanged",
    "SignerChanged",
    "UntrustedLibrary",
    "Invalid",
    "Locked",
    "NotFound",
    "Operations",
    "Taken",
    "Unavailable",
    "Unconfirmed",
    "Unsent",
    "WrongPassphrase",
    "WrongType",
    "describe",
    "download_signed",
    "export_signed",
    "own_meta",
    "trust_signer",
    "trust_mcp_server",
    "set_limits",
    "unlock_workflow",
    "user",
]
