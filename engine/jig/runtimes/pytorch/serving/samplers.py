# Written after k-diffusion's samplers (github.com/crowsonkb/k-diffusion): Copyright (c) 2022
# Katherine Crowson. MIT License; its notice in full is in `k-diffusion.LICENSE`, beside this file.
#
# JIG's changes: written again as JIG's own, for a flow model's alpha of 1 - sigma as well as
# k-diffusion's alpha of 1.

"""JIG's samplers (docs/ai/models/generating-images.md), written as k-diffusion writes them, so the
names mean what they do in ComfyUI. Each steps `x` down the sigmas, asking `denoise(x, sigma)`
for the picture it sees, and `step(i)` after each step, which raises to stop.

A latent at `sigma` is `alpha(sigma) * picture + sigma * noise`: for a flow model (Z-Image, Flux)
alpha is `1 - sigma`; for Stable Diffusion's, scaled as k-diffusion scales them, it's 1. The
multistep and SDE samplers are exponential integrators in lambda, `log(alpha / sigma)`, which for
an alpha of 1 are k-diffusion's own."""

from __future__ import annotations

import math
from collections.abc import Callable

import torch

Denoise = Callable[[torch.Tensor, float], torch.Tensor]
Step = Callable[[int], None]


class Sampling:
    """The steps' sigmas, and how a latent's noise and picture mix at each."""

    def __init__(self, sigmas: list[float], flow: bool, generator: torch.Generator):
        self.sigmas = sigmas
        self.flow = flow
        self.generator = generator

    def alpha(self, sigma: float) -> float:
        return 1.0 - sigma if self.flow else 1.0

    def lam(self, sigma: float) -> float:
        """lambda, `log(alpha / sigma)`: minus infinity at pure noise."""
        a = self.alpha(sigma)
        return -math.inf if a <= 0 else math.log(a / sigma)

    def noise(self, like: torch.Tensor) -> torch.Tensor:
        return torch.randn(like.shape, generator=self.generator, dtype=torch.float32).to(
            like.device
        )

    def ancestral(self, sigma: float, after: float, eta: float) -> tuple[float, float]:
        """Where an ancestral step goes before its noise is added, and the noise it adds, to
        land at `after`."""
        if after == 0 or eta == 0:
            return after, 0.0
        if self.flow:
            down = after * (1 + (after / sigma - 1) * eta)
            ratio = self.alpha(after) / self.alpha(down)
            return down, math.sqrt(max(after**2 - (down * ratio) ** 2, 0.0))
        up = min(after, eta * math.sqrt(after**2 * (sigma**2 - after**2) / sigma**2))
        return math.sqrt(after**2 - up**2), up


def euler(x: torch.Tensor, denoise: Denoise, s: Sampling, step: Step) -> torch.Tensor:
    for i, (sigma, after) in enumerate(zip(s.sigmas, s.sigmas[1:], strict=False)):
        d = (x - denoise(x, sigma)) / sigma
        x = x + d * (after - sigma)
        step(i)
    return x


def euler_ancestral(
    x: torch.Tensor, denoise: Denoise, s: Sampling, step: Step, eta: float = 1.0
) -> torch.Tensor:
    for i, (sigma, after) in enumerate(zip(s.sigmas, s.sigmas[1:], strict=False)):
        den = denoise(x, sigma)
        down, up = s.ancestral(sigma, after, eta)
        x = x + (x - den) / sigma * (down - sigma)
        if up:
            x = x * (s.alpha(after) / s.alpha(down)) + s.noise(x) * up
        step(i)
    return x


def heun(x: torch.Tensor, denoise: Denoise, s: Sampling, step: Step) -> torch.Tensor:
    for i, (sigma, after) in enumerate(zip(s.sigmas, s.sigmas[1:], strict=False)):
        d = (x - denoise(x, sigma)) / sigma
        guess = x + d * (after - sigma)
        if after == 0:
            x = guess
        else:
            d2 = (guess - denoise(guess, after)) / after
            x = x + (d + d2) / 2 * (after - sigma)
        step(i)
    return x


def _first_order(
    x: torch.Tensor, den: torch.Tensor, s: Sampling, sigma: float, after: float
) -> tuple[torch.Tensor, float]:
    """One exponential-integrator step from `sigma` to `after` with the picture `den` held
    still, and h, the step in lambda."""
    h = s.lam(after) - s.lam(sigma)
    # e^-h, as sigmas and alphas, which is 0 from pure noise rather than infinite's limit.
    shrink = (after / sigma) * (s.alpha(sigma) / s.alpha(after))
    return (after / sigma) * x + s.alpha(after) * (1 - shrink) * den, h


def dpmpp_2m(x: torch.Tensor, denoise: Denoise, s: Sampling, step: Step) -> torch.Tensor:
    old, h_old = None, math.inf
    for i, (sigma, after) in enumerate(zip(s.sigmas, s.sigmas[1:], strict=False)):
        den = denoise(x, sigma)
        if after == 0:
            x = den
        else:
            h = s.lam(after) - s.lam(sigma)
            use = den
            if old is not None and math.isfinite(h_old) and math.isfinite(h):
                r = h_old / h
                use = (1 + 1 / (2 * r)) * den - (1 / (2 * r)) * old
            x, h = _first_order(x, use, s, sigma, after)
            h_old = h
        old = den
        step(i)
    return x


def dpmpp_2m_sde(
    x: torch.Tensor, denoise: Denoise, s: Sampling, step: Step, eta: float = 1.0
) -> torch.Tensor:
    old, h_old = None, math.inf
    for i, (sigma, after) in enumerate(zip(s.sigmas, s.sigmas[1:], strict=False)):
        den = denoise(x, sigma)
        if after == 0:
            x = den
        else:
            h = s.lam(after) - s.lam(sigma)
            # e^-h and e^-(h + eta h), as sigmas and alphas, 0 from pure noise.
            shrink = (after / sigma) * (s.alpha(sigma) / s.alpha(after))
            kept = shrink ** (1 + eta)
            x = (after / sigma) * shrink**eta * x + s.alpha(after) * (1 - kept) * den
            if old is not None and math.isfinite(h_old) and math.isfinite(h):
                r = h_old / h
                x = x + s.alpha(after) * (1 - kept) * (1 / (2 * r)) * (den - old)
            if eta:
                x = x + s.noise(x) * after * math.sqrt(max(1 - shrink ** (2 * eta), 0.0))
            h_old = h
        old = den
        step(i)
    return x


def res_multistep(x: torch.Tensor, denoise: Denoise, s: Sampling, step: Step) -> torch.Tensor:
    """The picture taken as changing in a straight line in lambda through the last two, the
    step integrated exactly (RES's second order)."""
    old, h_old = None, math.inf
    for i, (sigma, after) in enumerate(zip(s.sigmas, s.sigmas[1:], strict=False)):
        den = denoise(x, sigma)
        if after == 0:
            x = den
        else:
            x_first, h = _first_order(x, den, s, sigma, after)
            if old is not None and math.isfinite(h_old) and math.isfinite(h):
                # alpha_after * h^2 * phi2(-h), phi2(-h) = (h - 1 + e^-h) / h^2.
                phi2 = (h - 1 + math.exp(-h)) / h**2
                x_first = x_first + s.alpha(after) * h**2 * phi2 * (den - old) / h_old
            x = x_first
            h_old = h
        old = den
        step(i)
    return x


SAMPLERS: dict[str, Callable[..., torch.Tensor]] = {
    "euler": euler,
    "euler_ancestral": euler_ancestral,
    "heun": heun,
    "dpmpp_2m": dpmpp_2m,
    "dpmpp_2m_sde": dpmpp_2m_sde,
    "res_multistep": res_multistep,
}
