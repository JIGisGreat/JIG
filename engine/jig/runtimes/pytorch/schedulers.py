"""What JIG runs of the image model families, and the sigmas of a picture's steps
(docs/ai/models/generating-images.md): the schedulers, written as k-diffusion and ComfyUI write
them, so the names mean what they do there, over each family's noise levels. Plain Python, so
Basic Scheduler runs without the worker; the samplers, which need PyTorch, are the worker's
(`serving/samplers.py`), named here for Sample's menu."""

from __future__ import annotations

import math

from ...messages import Listed, Message, msg
from .serving.noise import Noise, for_steps

SD = ("Stable Diffusion 1.5", "Stable Diffusion XL")
WAN = (
    "Wan 2.1 T2V 1.3B",
    "Wan 2.1 T2V 14B",
    "Wan 2.1 VACE 1.3B",
    "Wan 2.1 VACE 14B",
    "Wan 2.2 TI2V 5B",
)
# The families of each kind JIG runs; a file of another is refused when it's loaded. A
# checkpoint's text encoder is its family's (`headers.PIECES`), Stable Diffusion XL's two CLIPs.
RUNS: dict[str, tuple[str, ...]] = {
    "diffusion_models": ("Z-Image", *SD, "Flux.2 Klein 9B", "Krea 2", *WAN),
    "text_encoders": ("Qwen3 4B", "CLIP-L", "Qwen3 8B", "umT5-XXL", "Qwen3 0.6B", "Qwen3-VL 4B"),
    "vae": (
        "Flux.1",
        "Stable Diffusion",
        "Flux.2",
        "Wan 2.1",
        "Wan 2.2",
        "ACE-Step 1.5",
        "TripoSG",
    ),
    "loras": ("Z-Image", *SD, "Flux.2 Klein 9B", "Krea 2"),
    "checkpoints": SD,
    "controlnet": (*SD, "Z-Image"),
    "music_models": ("ACE-Step 1.5",),
    "3d_models": ("TripoSG",),
    "clip_vision": ("DINOv2 Large",),
}
# Why a file of a family JIG doesn't run can't be loaded as each kind, of a family it knows and
# one it doesn't.
NOT_RUN = {
    "diffusion_models": (
        msg("JIG doesn't run {family} diffusion models yet: it runs {runs}"),
        msg("JIG doesn't run these diffusion models yet: it runs {runs}"),
    ),
    "text_encoders": (
        msg("JIG doesn't run {family} text encoders yet: it runs {runs}"),
        msg("JIG doesn't run these text encoders yet: it runs {runs}"),
    ),
    "vae": (
        msg("JIG doesn't run {family} VAEs yet: it runs {runs}"),
        msg("JIG doesn't run these VAEs yet: it runs {runs}"),
    ),
    "loras": (
        msg("JIG doesn't run {family} LoRAs yet: it runs {runs}"),
        msg("JIG doesn't run these LoRAs yet: it runs {runs}"),
    ),
    "checkpoints": (
        msg("JIG doesn't run {family} checkpoints yet: it runs {runs}"),
        msg("JIG doesn't run these checkpoints yet: it runs {runs}"),
    ),
    "music_models": (
        msg("JIG doesn't run {family} music models yet: it runs {runs}"),
        msg("JIG doesn't run these music models yet: it runs {runs}"),
    ),
    "3d_models": (
        msg("JIG doesn't run {family} 3D models yet: it runs {runs}"),
        msg("JIG doesn't run these 3D models yet: it runs {runs}"),
    ),
    "clip_vision": (
        msg("JIG doesn't run {family} image encoders yet: it runs {runs}"),
        msg("JIG doesn't run these image encoders yet: it runs {runs}"),
    ),
    "controlnet": (
        msg("JIG doesn't run {family} ControlNets yet: it runs {runs}"),
        msg("JIG doesn't run these ControlNets yet: it runs {runs}"),
    ),
}
# A file in another kind's folder, by the kind its header says it is.
MISPLACED = {
    "diffusion_models": msg("{name} is a diffusion model: it goes in {folder}/"),
    "text_encoders": msg("{name} is a text encoder: it goes in {folder}/"),
    "vae": msg("{name} is a VAE: it goes in {folder}/"),
    "loras": msg("{name} is a LoRA: it goes in {folder}/"),
    "checkpoints": msg("{name} is a checkpoint: it goes in {folder}/"),
    "upscale_models": msg("{name} is an upscale model: it goes in {folder}/"),
    "face_restorers": msg("{name} is a face restorer: it goes in {folder}/"),
    "face_detectors": msg("{name} is a face detector: it goes in {folder}/"),
    "depth_models": msg("{name} is a depth model: it goes in {folder}/"),
    "background_models": msg("{name} is a background model: it goes in {folder}/"),
    "segment_models": msg("{name} is a segment model: it goes in {folder}/"),
    "speech_models": msg("{name} is a speech model: it goes in {folder}/"),
    "music_models": msg("{name} is a music model: it goes in {folder}/"),
    "3d_models": msg("{name} is a 3D model: it goes in {folder}/"),
    "clip_vision": msg("{name} is an image encoder: it goes in {folder}/"),
    "controlnet": msg("{name} is a ControlNet: it goes in {folder}/"),
}
# The kinds of the nodes beside the image nodes' steps, any of whose architectures is loaded:
# Spandrel tells an upscale model's or face restorer's when it loads, a face detector is one of
# two, and a depth or background model one of the sizes the store tells.
ANY_FAMILY = ("upscale_models", "face_restorers", "face_detectors", "depth_models")
ANY_FAMILY += ("background_models", "segment_models", "speech_models")

# Load Diffusion Model's Weight Type: Auto chooses fp8 when the file fits on the GPU only so.
WEIGHTS = [("auto", "Auto"), ("stored", "As Stored"), ("fp8", "fp8")]
SAMPLERS = [
    ("euler", "Euler"),
    ("euler_ancestral", "Euler Ancestral"),
    ("heun", "Heun"),
    ("dpmpp_2m", "DPM++ 2M"),
    ("dpmpp_2m_sde", "DPM++ 2M SDE"),
    ("res_multistep", "Res Multistep"),
]
SCHEDULERS = [
    ("simple", "Simple"),
    ("normal", "Normal"),
    ("karras", "Karras"),
    ("exponential", "Exponential"),
    ("sgm_uniform", "SGM Uniform"),
    ("beta", "Beta"),
]


def refused(kind: str, family: str) -> Message | None:
    """Why a file of `family` can't be loaded as `kind`, None when it can. An upscale model or
    face restorer of any architecture can be, as Spandrel tells which when it's loaded."""
    if family in RUNS.get(kind, ()) or kind in ANY_FAMILY:
        return None
    known, unknown = NOT_RUN[kind]
    runs = Listed(RUNS[kind])
    return Message(known, family=family, runs=runs) if family else Message(unknown, runs=runs)


def sigmas(family: str, scheduler: str, steps: int, denoise: float = 1.0) -> list[float]:
    """The sigmas of `steps` steps for a model of `family`, from the most noise to none (one
    more than the steps). Denoise below 1 takes the last steps of a longer schedule, so a
    picture to start from keeps that much of itself."""
    if steps < 1:
        raise ValueError("Steps is at least 1")
    if not 0 < denoise <= 1:
        raise ValueError("Denoise is more than 0 and at most 1")
    total = steps if denoise >= 1 else int(steps / denoise)
    # Flux.2's shift is its steps', those taken, so Sample can shift them for the picture's size.
    noise = for_steps(family, steps)
    if noise is None:
        raise ValueError(f"JIG doesn't run {family or 'these'} diffusion models yet")
    made = SCHEDULE[scheduler](noise, total)
    return [float(s) for s in made[-(steps + 1) :]]


def simple(noise: Noise, n: int) -> list[float]:
    table = noise.table()
    every = len(table) / n
    return [table[-(1 + int(i * every))] for i in range(n)] + [0.0]


def normal(noise: Noise, n: int, sgm: bool = False) -> list[float]:
    table = noise.table()
    start, end = noise.timestep(table[-1]), noise.timestep(table[0])
    count = n + 1 if sgm else n
    times = (
        [start + (end - start) * i / (count - 1) for i in range(count)] if count > 1 else [start]
    )
    if sgm:
        times = times[:-1]
    return [noise.sigma(t) for t in times] + [0.0]


def karras(noise: Noise, n: int, rho: float = 7.0) -> list[float]:
    table = noise.table()
    lo, hi = table[0] ** (1 / rho), table[-1] ** (1 / rho)
    ramp = [i / (n - 1) for i in range(n)] if n > 1 else [0.0]
    return [(hi + r * (lo - hi)) ** rho for r in ramp] + [0.0]


def exponential(noise: Noise, n: int) -> list[float]:
    table = noise.table()
    lo, hi = math.log(table[0]), math.log(table[-1])
    return [math.exp(hi + (lo - hi) * i / (n - 1)) if n > 1 else math.exp(hi) for i in range(n)] + [
        0.0
    ]


def beta(noise: Noise, n: int, a: float = 0.6, b: float = 0.6) -> list[float]:
    """Steps spread as a Beta distribution's quantiles, more at the start and the end."""
    table = noise.table()
    last = len(table) - 1
    out: list[float] = []
    seen: set[int] = set()
    for i in range(n):
        index = round(_beta_quantile(1 - i / n, a, b) * last)
        if index not in seen:
            seen.add(index)
            out.append(table[index])
    return out + [0.0]


SCHEDULE = {
    "simple": simple,
    "normal": normal,
    "karras": karras,
    "exponential": exponential,
    "sgm_uniform": lambda noise, n: normal(noise, n, sgm=True),
    "beta": beta,
}


def _beta_quantile(p: float, a: float, b: float) -> float:
    """The x a Beta(a, b) distribution has `p` of itself below, by halving."""
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if _beta_cdf(mid, a, b) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def _beta_cdf(x: float, a: float, b: float) -> float:
    """The regularized incomplete beta function, by its continued fraction (Lentz's way)."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    front = math.exp(
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x)
    )
    if x > (a + 1) / (a + b + 2):
        return 1 - _beta_cdf(1 - x, b, a)
    tiny = 1e-300
    c, d = 1.0, 1 - (a + b) * x / (a + 1)
    d = 1 / (d if abs(d) > tiny else tiny)
    f = d
    for m in range(1, 300):
        for numerator in (
            m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m)),
            -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1)),
        ):
            d = 1 + numerator * d
            d = 1 / (d if abs(d) > tiny else tiny)
            c = 1 + numerator / c
            c = c if abs(c) > tiny else tiny
            f *= c * d
        if abs(c * d - 1) < 1e-12:
            break
    return front * f / a
