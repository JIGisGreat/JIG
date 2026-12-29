"""Packages and default content (docs/library/sharing/README.md).

A **package** is a `.jig` file, a zip of a manifest and the documents it holds: workflows, prompts,
skills, agents, layouts, dashboards (each with what it uses), the catalogues they're in, workspaces
(without where each editor was in its content, `views.py`),
automations (in a shared package without what names this install's things), and in a backup
task lists, chats, the database and the window's layout, with their
files (pictures, a skill's resources), each at its path in the data folder (`zips.py` the zip,
`entries.py` what's in it). Even a single workflow exports as one. JSON packages and documents,
from before, still import; `Package` is any of them, going out or opened. Importing keeps ids where
they're free; for one that's taken, the conflict rule decides: replace it, keep both (the import
gets new ids, and references inside the package follow), or skip it. This module holds what doesn't
need the stores: references between documents, renaming them, fingerprints (and comparing one
with a sender's, `fingerprints.py`), signatures (`signing.py`) and the keys trusted to sign
(`signers.py`), and reading a file's contents; `Operations` gathers and writes.

**Default content** ships in ``defaults/`` as a package's contents laid out as files. On first start
it's copied into the user's locations, and from then on it's theirs. ``defaults.json`` in the data
folder remembers what each seeded default looked like, so JIG can tell an unchanged default (updated
when a newer version of JIG ships a newer one) from one the user changed (left alone, and offered in
Restore Defaults).

`Operations` calls these; the endpoints and nodes are adapters over the operations."""

from .carried_scripts import NOT_CARRIED, not_carried
from .defaults import (
    DEFAULTS_DIR,
    HOME_DASHBOARD,
    KINDS,
    STATE_VERSION,
    TEXT_KINDS,
    Defaults,
    compared,
    default_name,
    doc_fingerprint,
    fingerprint,
    normal,
)
from .entries import IMAGES, PREVIEWS, entries, named, open_file, private_copy, write_zip
from .fingerprints import compare_fingerprint, pasted_fingerprint
from .kinds import (
    ASSET_KINDS,
    AUTOMATION_PREFIX,
    CONFLICTS,
    DOCUMENT_KINDS,
    ICON,
    PACKAGE,
    PACKAGE_KINDS,
    PACKAGE_VERSION,
    PREFIXES,
    PROMPT,
    SHARED_KINDS,
    SIGNED_PACKAGE_VERSION,
    SINGLE,
    SINGULAR,
    WORKSPACE,
    WORKSPACE_VERSION,
    PackageError,
    free_id,
    words,
)
from .onto import RUNNERS, Filed, onto, reach
from .packages import (
    BACKGROUND,
    WINDOW_BACKGROUNDS,
    Package,
    Under,
    catalogues_for,
    catalogues_in,
    contents,
    empty_contents,
    file_fingerprint,
    file_size,
    files_of,
    is_background,
    make_local,
    opened,
    room_for,
    same_file,
    save_file,
    without_backgrounds,
)
from .pictures import HERE, REFUSED, WRITTEN, save_picture
from .prompt_files import prompt_file
from .references import (
    Renames,
    image_ids,
    item_reference,
    keys_in,
    reference,
    references,
    tool_catalogues,
)
from .secret_inputs import LEFT_OUT, SecretInputs, left_out, without_secrets
from .shared_automations import (
    arrives_off,
    left_behind,
    reads,
    shared_automation,
    takes_any,
)
from .signers import (
    InvalidSigner,
    OwnSigners,
    TrustedSigner,
    TrustedSigners,
    checked_name,
    public_key,
)
from .signing import NAMESPACE, CantSign, Checked, SignatureBroken, Signer, checked_zip
from .surql import restorable
from .surql_merging import merged
from .trust import acting, unchanged, without_never, without_shown
from .versions import (
    RELEASE,
    checked_version,
    compare_versions,
    moved,
    release,
    release_of,
    version_compared,
)
from .views import without_content
from .workspaces import (
    WORKSPACE_PREFIX,
    layout_without_content,
    without_live,
    workspace_document,
    workspace_layout,
    workspace_workflows,
)
from .zip_files import check_files, only
from .zips import MAX_SIZE, Source

__all__ = [
    "ASSET_KINDS",
    "AUTOMATION_PREFIX",
    "SHARED_KINDS",
    "CantSign",
    "Checked",
    "InvalidSigner",
    "NAMESPACE",
    "SignatureBroken",
    "Signer",
    "TrustedSigner",
    "TrustedSigners",
    "OwnSigners",
    "checked_name",
    "checked_zip",
    "public_key",
    "BACKGROUND",
    "CONFLICTS",
    "DEFAULTS_DIR",
    "DOCUMENT_KINDS",
    "Defaults",
    "Filed",
    "HOME_DASHBOARD",
    "ICON",
    "KINDS",
    "LEFT_OUT",
    "NOT_CARRIED",
    "MAX_SIZE",
    "PACKAGE",
    "PACKAGE_KINDS",
    "PACKAGE_VERSION",
    "PREFIXES",
    "PROMPT",
    "RUNNERS",
    "Package",
    "PackageError",
    "Renames",
    "SIGNED_PACKAGE_VERSION",
    "SINGLE",
    "SecretInputs",
    "SINGULAR",
    "Source",
    "STATE_VERSION",
    "TEXT_KINDS",
    "Under",
    "WINDOW_BACKGROUNDS",
    "WORKSPACE",
    "WORKSPACE_VERSION",
    "acting",
    "not_carried",
    "catalogues_for",
    "catalogues_in",
    "compare_fingerprint",
    "compared",
    "contents",
    "default_name",
    "doc_fingerprint",
    "empty_contents",
    "entries",
    "file_fingerprint",
    "file_size",
    "files_of",
    "fingerprint",
    "free_id",
    "is_background",
    "image_ids",
    "keys_in",
    "left_out",
    "layout_without_content",
    "make_local",
    "only",
    "moved",
    "pasted_fingerprint",
    "named",
    "normal",
    "onto",
    "open_file",
    "IMAGES",
    "PREVIEWS",
    "private_copy",
    "opened",
    "prompt_file",
    "reach",
    "reference",
    "shared_automation",
    "left_behind",
    "arrives_off",
    "reads",
    "takes_any",
    "item_reference",
    "references",
    "room_for",
    "same_file",
    "save_file",
    "tool_catalogues",
    "without_backgrounds",
    "without_content",
    "unchanged",
    "without_never",
    "without_secrets",
    "without_live",
    "without_shown",
    "words",
    "WORKSPACE_PREFIX",
    "workspace_document",
    "workspace_workflows",
    "workspace_layout",
    "write_zip",
    "restorable",
    "HERE",
    "REFUSED",
    "WRITTEN",
    "save_picture",
    "check_files",
    "merged",
    "RELEASE",
    "checked_version",
    "compare_versions",
    "release",
    "release_of",
    "version_compared",
]
