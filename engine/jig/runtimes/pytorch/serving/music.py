# Written after ACE-Step 1.5's handler (github.com/ACE-Music/ACE-Step-1.5): Copyright (c) 2026
# ACEStep. MIT License; its notice in full is in `ace-step.LICENSE`, beside this file.
#
# JIG's changes: what its handler gives the networks for text to music, and its turbo's corrected
# steps, written again as JIG's own steps, each on its own part.

"""Generate Music's steps (docs/ai/models/sound-and-3d.md#making-music), each on its own part, as
Encode Prompt, Sample and VAE Decode are: the caption and lyrics read by Qwen3 Embedding 0.6B, music
made by ACE-Step 1.5's transformer (`ace_step.py`) in eight steps, and its latent made sound by
ACE-Step's VAE, Oobleck as diffusers has it.

What each is given is as ACE-Step's own handler gives it for text to music with no planner: the
caption in its prompt with the instruction and the metas (BPM, key, duration) through the whole
text encoder, the lyrics with their language through its token embeddings alone, silence for the
source and the timbre. The steps are its turbo's, shifted by 3, each an Euler step corrected in
the Haar wavelet's two bands toward the clean estimate, as its handler corrects them for the
turbo (DCW, `double`). The sound is peak-normalized to -1 dBFS, as its handler's output is."""

from __future__ import annotations

import wave
from pathlib import Path
from typing import Any

import torch
from ace_step import hear
from devices import measured
from networks import Failed, tokenizer
from steps import read, write

RATE = 48000
# Samples a latent frame is: 25 a second.
FRAME = 1920
INSTRUCTION = "Fill the audio semantic mask based on the given conditions:"
PROMPT = "# Instruction\n{}\n\n# Caption\n{}\n\n# Metas\n{}<|endoftext|>\n"
LYRICS = "# Languages\n{}\n\n# Lyric\n{}<|endoftext|>"
# Qwen3 Embedding's tokenizer ends each text with its end of text, and reads at most this many.
END = 151643
MOST_CAPTION, MOST_LYRICS = 256, 2048
# The turbo's times, shifted by 3, as its handler has them for eight steps.
SHIFT = 3.0
# DCW's strengths for the low band (by the time) and the high band (by what's left of it), its
# handler's when the planner doesn't think first.
LOW, HIGH = 0.05, 0.02
# The latent frames decoded at once, and those either side read with them and dropped.
CHUNK, OVERLAP = 256, 32
PEAK = 10 ** (-1 / 20)


def _ids(text: str, most: int) -> list[int]:
    return tokenizer().encode(text, add_special_tokens=False).ids[: most - 1] + [END]


def metas(bpm: int, key: str, seconds: float) -> str:
    return (
        f"- bpm: {bpm or 'N/A'}\n- timesignature: N/A\n- keyscale: {key or 'N/A'}\n"
        f"- duration: {int(seconds)} seconds\n"
    )


def prompt(part: Any, body: dict[str, Any]) -> dict[str, Any]:
    """The caption's hidden states and the lyrics' token embeddings, kept as one tensor file."""
    p, done = part(body, "encoder"), {}
    if p.family is None or p.family.name != "Qwen3 0.6B":
        raise Failed(400, f"{p.name} isn't ACE-Step's text encoder, Qwen3 Embedding 0.6B")
    seconds = float(body["seconds"])
    caption = PROMPT.format(
        INSTRUCTION, body["caption"], metas(int(body["bpm"]), body["key"], seconds)
    )
    lyrics = LYRICS.format(body["language"], body["lyrics"])
    encoder = p.module
    device = next(encoder.parameters()).device
    with measured(done), torch.inference_mode():
        ids = torch.tensor([_ids(caption, MOST_CAPTION)], device=device)
        states = encoder(input_ids=ids).last_hidden_state[0]
        words = torch.tensor(_ids(lyrics, MOST_LYRICS), device=device)
        sung = encoder.embed_tokens(words)
        tensors = {"caption": states.float(), "lyrics": sung.float()}
        done["prompt"] = write(body["into"], tensors, {"encoder": "Qwen3 0.6B"})
    return done


def times(steps: int) -> list[float]:
    """The times of `steps` steps from noise, shifted as the turbo's are."""
    raw = [1 - i / steps for i in range(steps)]
    return [SHIFT * t / (1 + (SHIFT - 1) * t) for t in raw]


def corrected(x: torch.Tensor, clean: torch.Tensor, t: float) -> torch.Tensor:
    """DCW: `x`'s Haar bands each moved away from the clean estimate's, the low band more early
    and the high band more late, over the frames (zero past an odd last one)."""
    d = (x - clean).float()
    n = d.shape[1]
    padded = torch.nn.functional.pad(d, (0, 0, 0, n % 2))
    low = padded.view(d.shape[0], -1, 2, d.shape[2]).mean(2, keepdim=True)
    low = low.expand(-1, -1, 2, -1).reshape(padded.shape)[:, :n]
    moved = LOW * t * low + HIGH * (1 - t) * (d - low)
    return (x.float() + moved).to(x.dtype)


def generate(part: Any, body: dict[str, Any], on_step: Any) -> dict[str, Any]:
    """A latent of `seconds` of music from the prompt's tensors, from `seed`'s noise, said a
    step at a time."""
    p, done = part(body, "model"), {}
    model = p.need("music_models")
    device = next(model.parameters()).device
    dtype = next(model.parameters()).dtype
    frames = max(128, int(float(body["seconds"]) * RATE) // FRAME)
    steps = int(body.get("steps") or 8)
    hear(model, str(body["silence"]))
    with measured(done), torch.inference_mode():
        tensors, _ = read(body["prompt"])
        caption = tensors["caption"][None].to(device, dtype)
        lyrics = tensors["lyrics"][None].to(device, dtype)
        timbre = model.silent(750)[None].to(device, dtype)
        conditions = model.encoder(caption, lyrics, timbre)
        source = model.silent(frames)[None].to(device, dtype)
        context = torch.cat([source, torch.ones_like(source)], dim=-1)
        made = torch.Generator(device=device).manual_seed(int(body["seed"]))
        x = torch.randn(source.shape, generator=made, device=device, dtype=dtype)
        schedule = times(steps)
        on_step(0, steps)
        for i, t in enumerate(schedule):
            now = torch.full((1,), t, device=device, dtype=dtype)
            v = model.decoder(x, now, context, conditions)
            clean = x - v * t
            last = i == steps - 1
            x = clean if last else corrected(x - v * (t - schedule[i + 1]), clean, t)
            on_step(i + 1, steps)
        done["latent"] = write(body["into"], {"latent": x[0].float()}, {"frames": str(frames)})
    return done


def decode(part: Any, body: dict[str, Any], on_step: Any) -> dict[str, Any]:
    """The latent as a 48 kHz stereo WAV in `into`, decoded `CHUNK` frames at a time, each with
    its neighbours' `OVERLAP` either side so its edges sound as in the whole."""
    p, done = part(body, "vae"), {}
    if p.family is None or p.family.name != "ACE-Step 1.5":
        raise Failed(400, f"{p.name} isn't ACE-Step's VAE")
    vae = p.module
    device = next(vae.parameters()).device
    dtype = next(vae.parameters()).dtype
    with measured(done), torch.inference_mode():
        tensors, _ = read(body["latent"])
        latent = tensors["latent"].T[None].to(device, dtype)
        n = latent.shape[-1]
        pieces = []
        starts = range(0, n, CHUNK)
        on_step(0, len(starts))
        for i, start in enumerate(starts):
            lo, hi = max(0, start - OVERLAP), min(n, start + CHUNK + OVERLAP)
            sound = vae.decode(latent[:, :, lo:hi]).sample[0].float()
            keep = (start - lo) * FRAME
            pieces.append(sound[:, keep : keep + min(CHUNK, n - start) * FRAME].cpu())
            on_step(i + 1, len(starts))
        sound = torch.cat(pieces, dim=1)[:, : int(float(body["seconds"]) * RATE)]
    peak = float(sound.abs().max())
    if peak > 0:
        sound = sound * (PEAK / peak)
    samples = (sound.clamp(-1, 1) * 32767).round().to(torch.int16).T.contiguous().numpy()
    path = Path(body["into"]) / "music.wav"
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(samples.astype("<i2").tobytes())
    done |= {"sound": str(path), "seconds": len(samples) / RATE}
    return done


def vae(sd: dict[str, torch.Tensor], dtype: torch.dtype, load: Any) -> Any:
    """ACE-Step's VAE, diffusers' Oobleck as its `vae/config.json` configures it, its weights'
    norms folded into them once loaded."""
    from configs import ACE_STEP_VAE
    from diffusers import AutoencoderOobleck

    with torch.device("meta"):
        model = AutoencoderOobleck(**ACE_STEP_VAE)
    model = load(model, sd, {}, dtype)
    for module in model.modules():
        if hasattr(module, "weight_g"):
            torch.nn.utils.remove_weight_norm(module)
    return model
