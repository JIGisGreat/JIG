"""The sigmas of a picture's steps (docs/ai/models/generating-images.md): each scheduler over each
family's noise levels, as ComfyUI and Black Forest Labs' pipeline have them."""

from __future__ import annotations

import math

import pytest

from jig.runtimes.pytorch import schedulers
from jig.runtimes.pytorch.serving.noise import NOISE, Flow, flux2, for_size


@pytest.mark.parametrize("name", [s for s, _ in schedulers.SCHEDULERS])
def test_each_scheduler_falls_from_all_noise_to_none(name):
    got = schedulers.sigmas("Z-Image", name, 8)
    assert got[0] == pytest.approx(1.0) and got[-1] == 0.0
    assert all(a > b for a, b in zip(got, got[1:], strict=False))
    assert len(got) == 9 or name == "beta"


def test_simple_spreads_the_shifted_noise_levels_as_comfyui_does():
    got = schedulers.sigmas("Z-Image", "simple", 4)
    # Z-Image's shift of 3: sigma = 3t / (1 + 2t), at t = 1, 3/4, 1/2 and 1/4.
    assert got == pytest.approx([1.0, 0.9, 0.75, 0.5, 0.0])
    # Denoise takes a longer schedule's last steps.
    assert schedulers.sigmas("Z-Image", "simple", 2, 0.5) == pytest.approx([0.75, 0.5, 0.0])
    with pytest.raises(ValueError, match="doesn't run Flux.1"):
        schedulers.sigmas("Flux.1", "simple", 4)


def test_flux2s_noise_levels_are_shifted_for_its_steps_as_black_forest_labs_shifts_them():
    # mu for 1,024 × 1,024 (4,096 patches) in 4 steps, between its lines for 10 and 200 steps.
    mu = 2.29124
    shifted = [math.exp(mu) * t / (1 + (math.exp(mu) - 1) * t) for t in (1, 0.75, 0.5, 0.25)]
    got = schedulers.sigmas("Flux.2 Klein 9B", "simple", 4)
    assert got == pytest.approx([*shifted, 0.0], abs=1e-4)
    # More steps, less shift.
    fewer, more = (schedulers.for_steps("Flux.2 Klein 9B", n) for n in (4, 28))
    assert isinstance(fewer, Flow) and isinstance(more, Flow) and more.shift < fewer.shift


def test_stable_diffusions_noise_levels_are_its_trainings_as_comfyui_has_them():
    got = schedulers.sigmas("Stable Diffusion XL", "karras", 4)
    assert got[0] == pytest.approx(14.6146, abs=1e-4)
    assert got[-2] == pytest.approx(0.0292, abs=1e-4) and got[-1] == 0.0
    # Normal steps evenly through its 1,000 timesteps, from the last to the first.
    normal = schedulers.sigmas("Stable Diffusion 1.5", "normal", 2)
    noise = NOISE["Stable Diffusion 1.5"]
    assert normal == pytest.approx([noise.sigma(999), noise.sigma(0), 0.0])
    # A sigma is told to the model as the nearest timestep.
    assert noise.timestep(noise.sigma(500)) == 500
    assert noise.timestep(noise.sigma(500.4)) == 500


def test_sample_shifts_flux2s_sigmas_for_the_pictures_size():
    made = schedulers.sigmas("Flux.2 Klein 9B", "simple", 4)
    # 1,024 × 1,024's are as Basic Scheduler made them, and another family's are never changed.
    assert for_size("Flux.2 Klein 9B", made, 1024, 1024) == pytest.approx(made)
    z = schedulers.sigmas("Z-Image", "simple", 4)
    assert for_size("Z-Image", z, 512, 512) == z
    # 512 × 512's are the same times shifted by 512 × 512's shift, less.
    small = for_size("Flux.2 Klein 9B", made, 512, 512)
    shift = flux2(4, 512 * 512).shift
    times = (1, 0.75, 0.5, 0.25)
    assert small == pytest.approx([shift * t / (1 + (shift - 1) * t) for t in times] + [0.0])
    assert small[1] < made[1] and shift < flux2(4).shift
