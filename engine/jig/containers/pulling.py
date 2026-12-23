"""An image pulled (docs/editors/containers/managing.md#pulling-an-image): Docker's `/images/create`
streams a line of JSON for each layer's progress, which JIG adds up into bytes done of bytes
known, as a model download says its progress."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ..messages import Message, msg
from .client import Api, checked
from .errors import Refused

FAILED = msg("Couldn't pull {name}: {why}")

Progress = Callable[[dict[str, Any]], None]


def reference(image: str, tag: str = "") -> tuple[str, str, str]:
    """What Docker is asked to pull, `fromImage` and `tag`, and its name as shown
    (`nginx:latest`). An image without a tag or digest is pulled at `latest`, never every
    tag."""
    image, tag = image.strip(), tag.strip()
    checked(image, "image")
    if "@" in image:
        return image, "", image
    last = image.rsplit("/", 1)[-1]
    if ":" in last:
        image, _, had = image.rpartition(":")
        tag = tag or had
    tag = tag or "latest"
    checked(tag, "tag")
    return image, tag, f"{image}:{tag}"


class Layers:
    """Each layer's bytes, from the lines as they come."""

    def __init__(self) -> None:
        self.sizes: dict[str, tuple[int, int]] = {}
        self.step = "download"

    def read(self, line: dict[str, Any]) -> None:
        layer = str(line.get("id") or "")
        status = str(line.get("status") or "")
        detail = line.get("progressDetail") or {}
        if not layer or status.startswith(("Pulling from", "Digest", "Status")):
            return  # the image's own, not a layer's
        done, total = self.sizes.get(layer, (0, 0))
        if status == "Downloading" and detail.get("total"):
            done, total = int(detail.get("current") or 0), int(detail["total"])
        elif status in ("Download complete", "Pull complete", "Already exists"):
            done = total
        elif status == "Extracting":
            done, self.step = total, "extract"
        self.sizes[layer] = (done, total)

    def progress(self) -> dict[str, Any]:
        return {
            "step": self.step,
            "done": sum(d for d, _ in self.sizes.values()),
            "total": sum(t for _, t in self.sizes.values()),
            "layers": len(self.sizes),
        }


async def pull(api: Api, image: str, tag: str, progress: Progress) -> dict[str, Any]:
    """Pull an image, saying its progress as each line comes: its name and id once it's here."""
    from_image, tag, shown = reference(image, tag)
    params = {"fromImage": from_image, **({"tag": tag} if tag else {})}
    layers = Layers()
    async with api.lines("/images/create", params, Message(FAILED, name=shown)) as lines:
        async for line in lines:
            if line.get("error") or line.get("errorDetail"):
                why = line.get("error") or (line.get("errorDetail") or {}).get("message")
                raise Refused(Message(FAILED, name=shown, why=str(why)))
            layers.read(line)
            progress(layers.progress())
    doc = await api.get(f"/images/{checked(shown, 'image')}/json", what="image", name=shown)
    return {"image": shown, "id": str(doc.get("Id") or "")}
