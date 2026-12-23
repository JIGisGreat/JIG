"""What the Git nodes share."""

from ...node import Input, Output
from ..common import RELATIVE

FOLDER = f"The repository's folder, or a folder in it. {RELATIVE}; empty is the files folder itself"
TOKEN = (
    "An access token for an https:// remote, such as a GitHub personal access token, sent only "
    "to the remote's host. Typed here, it's saved in the workflow: link Get Environment Variable "
    "to keep it in a variable instead. Empty: Git signs in as it does in a terminal (SSH keys, "
    "credential helpers)"
)
USERNAME = (
    "The name to sign in with beside Token. Empty: x-access-token, which GitHub, GitLab and "
    "Gitea take"
)
REMOTE = "The remote, such as origin. Empty: the branch's upstream's, or origin"
FOLDER_OUT = (
    "The folder it worked in. Link it to the next node's Folder (another Git node's, Save "
    "Text's) and that node runs after this one"
)


def folder() -> Input:
    return Input(str, subtype="dir_path", description=FOLDER)


def token() -> Input:
    return Input(str, secret=True, description=TOKEN)


def username() -> Input:
    return Input(str, description=USERNAME)


def folder_out() -> Output:
    return Output(str, id="folder", name="Folder", description=FOLDER_OUT)
