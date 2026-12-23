"""Each diffusion model family's noise levels (docs/ai/models/generating-images.md): how much noise,
sigma, it was trained at for each of its timesteps, and how it's told one. Plain Python, read by
the engine's Basic Scheduler (`schedulers.py`) and the worker's Sample alike.

A flow model's (Z-Image, Flux.2, Krea 2, Wan) latent at sigma is `(1 - sigma) · picture + sigma ·
noise`; a discrete model's (Stable Diffusion's), scaled as k-diffusion scales it, `picture + sigma
· noise`, its sigmas from its training's betas."""

from __future__ import annotations

import functools
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Flow:
    """A flow model's noise levels: its sigma the time shifted by `shift` (Z-Image's 3), the
    model given its time as `sigma * multiplier`."""

    shift: float = 3.0
    multiplier: float = 1000.0
    steps: int = 1000
    flow = True

    def sigma(self, timestep: float) -> float:
        t = timestep / self.multiplier
        return self.shift * t / (1 + (self.shift - 1) * t)

    def timestep(self, sigma: float) -> float:
        return sigma * self.multiplier

    def table(self) -> list[float]:
        """Each of its training's noise levels, the least first."""
        return [self.sigma(k / self.steps * self.multiplier) for k in range(1, self.steps + 1)]

    def start(self, sigma: float) -> float:
        """How much of the noise the first step's latent has."""
        return sigma


@dataclass(frozen=True)
class Discrete:
    """A model trained at `steps` noise levels, its betas rising from `start` to `end` as their
    square roots do ("scaled linear", Stable Diffusion's), and given a level by its index."""

    beta_start: float = 0.00085
    beta_end: float = 0.012
    steps: int = 1000
    flow = False

    def table(self) -> list[float]:
        """Each of its training's noise levels, the least first."""
        return list(_discrete(self.beta_start, self.beta_end, self.steps))

    def sigma(self, timestep: float) -> float:
        """The sigma at `timestep`, between two levels as their logarithms are."""
        table = _discrete(self.beta_start, self.beta_end, self.steps)
        t = min(max(timestep, 0.0), self.steps - 1.0)
        low = math.floor(t)
        high = min(low + 1, self.steps - 1)
        w = t - low
        return math.exp((1 - w) * math.log(table[low]) + w * math.log(table[high]))

    def timestep(self, sigma: float) -> float:
        """The level nearest `sigma`, as ComfyUI tells it."""
        table = _discrete(self.beta_start, self.beta_end, self.steps)
        if sigma <= 0:
            return 0.0
        log = math.log(sigma)
        return float(min(range(self.steps), key=lambda i: abs(math.log(table[i]) - log)))

    def start(self, sigma: float) -> float:
        """How much of the noise the first step's latent has: from pure noise, its whole
        variance (`sqrt(1 + sigma²)`), as ComfyUI starts it."""
        top = _discrete(self.beta_start, self.beta_end, self.steps)[-1]
        return math.sqrt(1 + sigma**2) if sigma >= top * (1 - 1e-5) else sigma


@functools.cache
def _discrete(beta_start: float, beta_end: float, steps: int) -> tuple[float, ...]:
    lo, hi = math.sqrt(beta_start), math.sqrt(beta_end)
    kept, out = 1.0, []
    for i in range(steps):
        beta = (lo + (hi - lo) * i / (steps - 1)) ** 2
        kept *= 1 - beta
        out.append(math.sqrt((1 - kept) / kept))
    return tuple(out)


def flux2(steps: int, pixels: int = 1024 * 1024) -> Flow:
    """Flux.2's noise levels, shifted by more for fewer steps and bigger pictures, as Black Forest
    Labs' pipeline shifts them: by e^mu, mu read off two lines (for 10 steps and for 200) at the
    picture's patches, 16 × 16 pixels each, and between them at `steps`."""
    patches = pixels / 256
    at_200 = 0.00016927 * patches + 0.45666666
    if patches > 4300:
        return Flow(shift=math.exp(at_200))
    at_10 = 8.73809524e-05 * patches + 1.89833333
    mu = at_10 + (at_200 - at_10) * (steps - 10) / 190
    return Flow(shift=math.exp(mu))


def krea2(pixels: int | None = None) -> Flow:
    """Krea 2's noise levels, as diffusers' pipeline shifts them: Turbo's (`pixels` None) by
    e^1.15, Raw's by e^mu, mu read off a line from 0.5 at 256 tokens to 1.15 at 6,400 at the
    picture's, 16 × 16 pixels each."""
    if pixels is None:
        return Flow(shift=math.exp(1.15))
    mu = 0.5 + (pixels / 256 - 256) * 0.65 / 6144
    return Flow(shift=math.exp(mu))


# The noise levels of Krea 2 Turbo, its own or its LoRA on Raw (`levels`).
TURBO = "Krea 2 Turbo"


def levels(family: str, files: list[str]) -> str:
    """Which noise levels a diffusion model of `family` takes, from its file and its LoRAs'
    (`files`): Krea 2's are Turbo's when one of them is named so (`turbo`), as Comfy-Org and Krea
    name Turbo and its LoRA on Raw, any other's its family's."""
    named = (f.replace("\\", "/").rpartition("/")[2].lower() for f in files)
    if family == "Krea 2" and any("turbo" in name for name in named):
        return TURBO
    return family


Noise = Flow | Discrete


def at_fraction(noise: Noise, fraction: float) -> float:
    """The sigma `fraction` of the way through `noise`'s levels from the most, as ComfyUI tells a
    ControlNet's Start and End: no limit at 0, and none left at 1."""
    if fraction <= 0:
        return math.inf
    if fraction >= 1:
        return 0.0
    last = noise.steps - 1 if isinstance(noise, Discrete) else noise.multiplier
    return noise.sigma((1 - fraction) * last)


NOISE: dict[str, Noise] = {
    "Z-Image": Flow(shift=3.0),
    "Stable Diffusion 1.5": Discrete(),
    "Stable Diffusion XL": Discrete(),
    # Its shift is its schedule's (`for_steps`); the sampler needs only that it's a flow.
    "Flux.2 Klein 9B": flux2(4),
    "Krea 2": krea2(1024 * 1024),
    # Wan 2.1's models are shifted by 8, as ComfyUI has them (its VACE workflow's too).
    "Wan 2.1 T2V 1.3B": Flow(shift=8.0),
    "Wan 2.1 T2V 14B": Flow(shift=8.0),
    "Wan 2.1 VACE 1.3B": Flow(shift=8.0),
    "Wan 2.1 VACE 14B": Flow(shift=8.0),
    # Wan 2.2 TI2V by 5, as its own configuration has it.
    "Wan 2.2 TI2V 5B": Flow(shift=5.0),
}


def for_steps(family: str, steps: int) -> Noise | None:
    """`family`'s noise levels for `steps` steps (Krea 2 Turbo's for `TURBO`): Flux.2's and Krea 2
    Raw's for a picture of 1,024 × 1,024, as Basic Scheduler isn't told the picture's size
    (`for_size` shifts them for it)."""
    if family == TURBO:
        return krea2()
    return _sized(family, steps, 1024 * 1024) or NOISE.get(family)


def _sized(family: str, steps: int, pixels: int) -> Flow | None:
    """The noise levels of a family whose shift is the picture's size's, None for another."""
    if family.startswith("Flux.2"):
        return flux2(steps, pixels)
    if family == "Krea 2":
        return krea2(pixels)
    return None


def for_size(family: str, sigmas: list[float], width: int, height: int) -> list[float]:
    """Sigmas made for 1,024 × 1,024 shifted for a picture of `width` × `height`: Flux.2's and
    Krea 2 Raw's, whose shift is the picture's size's, each taken back to its time and shifted
    again; any other family's (Krea 2 Turbo's too) as they are."""
    steps = len(sigmas) - 1
    made = _sized(family, steps, 1024 * 1024)
    if made is None or steps < 1:
        return sigmas
    wanted = _sized(family, steps, width * height)
    assert wanted is not None
    out = []
    for sigma in sigmas:
        t = sigma / (made.shift - (made.shift - 1) * sigma)
        out.append(wanted.shift * t / (1 + (wanted.shift - 1) * t))
    return out
