"""Save Image."""

from ... import files
from ...exr import COMPRESSIONS, DEPTHS
from ...images import SAVE_FORMATS
from ...node import Input, Node, Output, node
from ..common import FILE, FOLDER, if_exists_inputs, saved
from .read import IMAGE

# What an empty list saves: nothing, so no file to name.
NONE_SAVED = {"path": "", "folder": "", "file_name": ""}


@node(
    "image.save",
    label="Save Image",
    category="Image",
    side_effects="Writes a file",
    icon="lucide:save",
    search=("picture", "photo", "export", "write", "convert", "png", "jpeg", "webp", "openexr"),
)
class SaveImage(Node):
    """Save an image as a file, as the save nodes save. Format (PNG, JPEG, WebP or EXR) gives
    File its extension, replacing a picture's own; Quality is JPEG's and WebP's, Depth and
    Compression EXR's. A photo is turned as its EXIF says and the rest of its metadata isn't
    kept; a JPEG, which can't be transparent, has the transparent parts white. An EXR keeps an
    EXR's values, and has a picture's colour made linear; an EXR saved as anything else is shown
    through Standard. Given a list of images, it saves each, numbered after File with Delimiter
    and Padding (shot.001.png, shot.002.png…): with If Exists Overwrite the same names each
    time, with Number the next free ones. Outputs the image, to go on from, the file's path,
    folder and name (a list's first), and Paths, every file's."""

    image = Input("image", description=f"{IMAGE}, or a list of them, each saved")
    folder = Input(str, subtype="dir_path", description=FOLDER)
    file = Input(
        str,
        default="image",
        subtype="file_path",
        folder="folder",
        description=f"{FILE}. Its extension is Format's, which replaces a picture's",
    )
    format = Input(
        "enum",
        options=SAVE_FORMATS,
        default="png",
        description="The kind of file, which gives File its extension",
    )
    quality = Input(
        int,
        default=90,
        min=0,
        max=100,
        description="How good it looks against how big the file is: 0 smallest, 100 best",
        usage_by_menu=("format", ["jpg", "webp"]),
    )
    depth = Input(
        "enum",
        options=DEPTHS,
        default="half",
        description="An EXR's floats: half (16 bits) is plenty for colour, full (32) for data",
        usage_by_menu=("format", ["exr"]),
    )
    compression = Input(
        "enum",
        options=COMPRESSIONS,
        default="zip",
        description="How an EXR is made smaller: ZIP and PIZ lose nothing, DWAA is smallest",
        usage_by_menu=("format", ["exr"]),
    )
    if_exists, delimiter, padding = if_exists_inputs(lists=True)
    out = Output("image", id="image", name="Image")
    path = Output(str, description="The file's path; a list's first")
    folder_out = Output(str, id="folder", name="Folder")
    file_name = Output(str, description="The file's name; a list's first")
    paths = Output("json", description="Every file's path, in the list's order")

    async def run(
        self,
        image: str | list[str],
        folder: str,
        file: str,
        format: str,
        quality: int,
        depth: str,
        compression: str,
        if_exists: str,
        delimiter: str,
        padding: int,
    ) -> dict:
        # One image is saved as it always was; each of a list is numbered (`listed`).
        listed = files.Listed() if isinstance(image, list) else None
        saved_paths = []
        for one in image if isinstance(image, list) else [image]:
            saved_paths.append(
                await self.ctx.ops.save_image(
                    one,
                    folder,
                    file,
                    format=format,
                    quality=quality,
                    depth=depth,
                    compression=compression,
                    if_exists=if_exists,
                    padding=padding,
                    delimiter=delimiter,
                    listed=listed,
                    cause=self.ctx.cause,
                )
            )
        first = saved(saved_paths[0]) if saved_paths else NONE_SAVED
        return {"image": image, **first, "paths": [str(p) for p in saved_paths]}
