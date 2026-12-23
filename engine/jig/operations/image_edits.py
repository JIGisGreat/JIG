"""Images changed (docs/graph/images/editing.md#transforms, #colour, #compositing): Crop, Rotate,
Flip and Scale, the colour nodes', and the compositing nodes', each image value read, changed by
`image_edits`, `image_colour`, `image_compose` or `image_channels` off the event loop, and kept as
a new reference in the cache, an EXR as an EXR and any other picture as a PNG. Nothing of the
user's is changed, so they're logged as nothing; the result is saved by Save Image. Levels
measures one. A model's mark on what's read is carried into what's kept, a composite's joined
(docs/architecture/safeguards/generated-media.md#edits)."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from pathlib import Path

from .. import (
    curves,
    exr,
    image_channels,
    image_colour,
    image_compose,
    image_edits,
    images,
    provenance,
)
from ..image_edits import Planes
from .base import Cause, Invalid, OperationsBase, _os_message


class ImageEditOps(OperationsBase):
    # `ImageOps`'.
    keep_image: Callable[..., str]
    keep_planes: Callable[..., str]
    image_file: Callable[..., Path]

    async def _edited(
        self, value: str, change: Callable[[Planes], Planes], cause: Cause | None
    ) -> str:
        path = self.image_file(value, cause=cause)

        def work() -> str:
            image = image_edits.read(path)
            made = change(image)
            if made is image and images.image_id(value.strip()) is not None:
                return value.strip()
            return self.keep_planes(made, path.name, provenance.of_file(path))

        return await self._off_loop(work)

    async def _composed(
        self,
        values: dict[str, str | None],
        change: Callable[[dict[str, Planes | None]], Planes],
        cause: Cause | None,
    ) -> str:
        """Several image values read and made into one, kept; one of them given back as it came,
        its own reference. An optional one is None, or empty for none (`_optional`)."""
        paths = {
            k: None if v is None else self.image_file(v, cause=cause) for k, v in values.items()
        }

        def work() -> str:
            read = {k: image_edits.read(p) if p else None for k, p in paths.items()}
            made = change(read)
            for k, image in read.items():
                value = (values[k] or "").strip()
                if made is image and images.image_id(value) is not None:
                    return value
            given = [p for p in paths.values() if p is not None]
            mark = provenance.joined(provenance.of_file(p) for p in given)
            return self.keep_planes(made, given[0].name, mark)

        return await self._off_loop(work)

    async def _off_loop[T](self, work: Callable[[], T]) -> T:
        try:
            return await asyncio.to_thread(work)
        except (image_edits.Unworkable, images.NotAnImage, exr.NotAnExr) as e:
            raise Invalid(str(e)) from e
        except OSError as e:
            raise Invalid(_os_message(e)) from e

    async def crop_image(
        self,
        value: str,
        x: int = 0,
        y: int = 0,
        width: int = 0,
        height: int = 0,
        *,
        alpha_crop: bool = False,
        cause: Cause | None = None,
    ) -> str:
        """An image cut to the rectangle whose bottom-left corner is X, Y, from its bottom-left,
        Width by Height (0 to the edge); with `alpha_crop` its size kept and the rest
        transparent (`image_edits.crop`)."""
        return await self._edited(
            value, lambda i: image_edits.crop(i, x, y, width, height, alpha_crop), cause
        )

    async def rotate_image(
        self,
        value: str,
        degrees: float,
        *,
        expand: bool = False,
        interpolation: str = "bilinear",
        cause: Cause | None = None,
    ) -> str:
        """An image turned clockwise about its centre, the canvas kept or grown to hold it
        (`image_edits.rotate`)."""
        return await self._edited(
            value, lambda i: image_edits.rotate(i, degrees, expand, interpolation), cause
        )

    async def flip_image(self, value: str, axis: str = "x", *, cause: Cause | None = None) -> str:
        """An image mirrored on X (left and right), Y (top and bottom) or XY."""
        return await self._edited(value, lambda i: image_edits.flip(i, axis), cause)

    async def scale_image(
        self,
        value: str,
        x: float = 1.0,
        y: float = 1.0,
        *,
        space: str = "relative",
        interpolation: str = "bilinear",
        cause: Cause | None = None,
    ) -> str:
        """An image scaled by X and Y (Relative) or to X by Y pixels (Absolute, a 0 keeping its
        shape), through `interpolation` (`image_edits.scale`)."""
        return await self._edited(
            value, lambda i: image_edits.scale(i, space, x, y, interpolation), cause
        )

    async def bright_contrast_image(
        self,
        value: str,
        brightness: float = 0.0,
        contrast: float = 0.0,
        *,
        cause: Cause | None = None,
    ) -> str:
        """An image's colour brightened and given contrast, each from -100 to 100, as Blender's
        Brightness/Contrast."""
        return await self._edited(
            value, lambda i: image_colour.bright_contrast(i, brightness, contrast), cause
        )

    async def hue_saturation_value_image(
        self,
        value: str,
        hue: float = 0.5,
        saturation: float = 1.0,
        hsv_value: float = 1.0,
        *,
        factor: float = 1.0,
        cause: Cause | None = None,
    ) -> str:
        """An image's hue turned (0.5 none), its saturation and value multiplied
        (`image_colour.hue_saturation_value`)."""
        return await self._edited(
            value,
            lambda i: image_colour.hue_saturation_value(i, hue, saturation, hsv_value, factor),
            cause,
        )

    async def white_balance_image(
        self,
        value: str,
        temperature: float = 6500.0,
        tint: float = 10.0,
        *,
        factor: float = 1.0,
        cause: Cause | None = None,
    ) -> str:
        """An image lit by the white of Temperature (kelvin) and Tint made neutral, as Blender's
        White Point (`image_colour.white_balance`)."""
        return await self._edited(
            value, lambda i: image_colour.white_balance(i, temperature, tint, factor), cause
        )

    async def exposure_image(
        self, value: str, stops: float = 0.0, *, cause: Cause | None = None
    ) -> str:
        """An image's colour times 2 to the power of `stops`."""
        return await self._edited(value, lambda i: image_colour.exposure(i, stops), cause)

    async def gamma_image(
        self, value: str, gamma: float = 1.0, *, cause: Cause | None = None
    ) -> str:
        """An image's colour raised to `gamma`, as Blender's Gamma."""
        return await self._edited(value, lambda i: image_colour.gamma(i, gamma), cause)

    async def invert_image(
        self,
        value: str,
        *,
        colour: bool = True,
        alpha: bool = False,
        factor: float = 1.0,
        cause: Cause | None = None,
    ) -> str:
        """An image's colour, and with `alpha` its alpha, made 1 minus itself."""
        return await self._edited(
            value, lambda i: image_colour.invert(i, colour, alpha, factor), cause
        )

    async def rgb_curves_image(
        self,
        value: str,
        curve: object = None,
        *,
        factor: float = 1.0,
        black: str = "#000000",
        white: str = "#ffffff",
        cause: Cause | None = None,
    ) -> str:
        """An image's channels put through a curve mapping between its Black and White Levels,
        as Blender's RGB Curves (`image_colour.rgb_curves`)."""
        try:
            mapping = curves.checked(curve or {}, "rgb")
        except (TypeError, ValueError) as e:
            raise Invalid("Curve is a curve mapping: {error}", error=str(e)) from e
        return await self._edited(
            value, lambda i: image_colour.rgb_curves(i, mapping, factor, black, white), cause
        )

    async def image_levels(
        self, value: str, channel: str = "combined", *, cause: Cause | None = None
    ) -> dict[str, float]:
        """An image channel's Mean, Standard Deviation, Minimum and Maximum in linear light, as
        Blender's Levels (`image_colour.levels`)."""
        path = self.image_file(value, cause=cause)
        return await self._off_loop(lambda: image_colour.levels(image_edits.read(path), channel))

    async def mix_image(
        self,
        a: str,
        b: str,
        *,
        blend: str = "mix",
        factor: float = 1.0,
        mask: str | None = None,
        use_alpha: bool = False,
        clamp: bool = False,
        cause: Cause | None = None,
    ) -> str:
        """Image B blended onto image A by `blend`, one of Blender's Mix's blend modes, by Factor
        times the Mask (`image_compose.mix`)."""
        return await self._composed(
            {"a": a, "b": b, "mask": _optional(mask)},
            lambda i: image_compose.mix(
                _given(i["a"]), _given(i["b"]), blend, factor, i["mask"], use_alpha, clamp
            ),
            cause,
        )

    async def alpha_over_image(
        self,
        background: str,
        foreground: str,
        *,
        factor: float = 1.0,
        mask: str | None = None,
        convert_premultiplied: bool = False,
        premultiplied: float = 0.0,
        cause: Cause | None = None,
    ) -> str:
        """The foreground image over the background by its alpha (`image_compose.alpha_over`)."""
        return await self._composed(
            {"background": background, "foreground": foreground, "mask": _optional(mask)},
            lambda i: image_compose.alpha_over(
                _given(i["background"]),
                _given(i["foreground"]),
                factor,
                i["mask"],
                convert_premultiplied,
                premultiplied,
            ),
            cause,
        )

    async def set_alpha_image(
        self,
        value: str,
        alpha: float = 1.0,
        *,
        mask: str | None = None,
        mode: str = "apply_mask",
        cause: Cause | None = None,
    ) -> str:
        """An image's alpha multiplied by Alpha times the Mask, or replaced by it
        (`image_compose.set_alpha`)."""
        return await self._composed(
            {"image": value, "mask": _optional(mask)},
            lambda i: image_compose.set_alpha(_given(i["image"]), alpha, i["mask"], mode),
            cause,
        )

    async def separate_colour_image(
        self,
        value: str,
        *,
        mode: str = "rgb",
        ycc_mode: str = "itu709",
        cause: Cause | None = None,
    ) -> dict[str, str]:
        """An image's channels in a colour model, each kept as a grey image
        (`image_channels.separate`): red, green, blue (or the mode's) and alpha."""
        path = self.image_file(value, cause=cause)

        def work() -> dict[str, str]:
            made = image_channels.separate(image_edits.read(path), mode, ycc_mode)
            mark = provenance.of_file(path)
            return {k: self.keep_planes(p, path.name, mark) for k, p in made.items()}

        return await self._off_loop(work)

    async def combine_colour_image(
        self,
        red: str | None = None,
        green: str | None = None,
        blue: str | None = None,
        alpha: str | None = None,
        *,
        mode: str = "rgb",
        ycc_mode: str = "itu709",
        cause: Cause | None = None,
    ) -> str:
        """An image of grey channels in a colour model (`image_channels.combine`), at least one
        given."""
        given = {"red": red, "green": green, "blue": blue, "alpha": alpha}
        if not any((v or "").strip() for v in given.values()):
            raise Invalid("Combine Colour needs at least one channel")
        return await self._composed(
            {k: _optional(v) for k, v in given.items()},
            lambda i: image_channels.combine(i, mode, ycc_mode),
            cause,
        )


def _optional(value: str | None) -> str | None:
    return value if (value or "").strip() else None


def _given(image: Planes | None) -> Planes:
    assert image is not None  # an image `_composed` was given
    return image
