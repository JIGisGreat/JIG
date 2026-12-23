"""Transcribe Audio's model (docs/ai/models/sound-and-3d.md#transcribing): Whisper, transformers'
network, its shape read from its weights (the openai/whisper-* repositories' `model.safetensors`,
any multilingual size) and its generation settings made here from its vocabulary's layout, so no
repository's config or code is read. Its tokenizer is large-v3-turbo's, shipped beside this file
(`whisper-tokenizer.json.xz`, MIT), whose text tokens every multilingual Whisper shares.

The sound comes as a 16 kHz mono WAV, which the engine has FFmpeg make. Its language is told
from its first 30 seconds unless it's given; longer sound is transcribed 30 seconds at a time,
each window starting where the last full segment ended, as Whisper's own transcribe does, and
tried again warmer when what comes out repeats itself or is unsure. Each segment is said with
when it starts and ends, in seconds."""

from __future__ import annotations

import math
import re
import wave
from typing import Any

import numpy as np
import speaking
import torch
from configs import WHISPER, WHISPER_SUPPRESS
from devices import measured
from languages import CODES
from networks import Failed, tokenizer
from safetensors.torch import load_file
from torch import nn

RATE = 16000
# The sound one window holds, in samples.
WINDOW = 30 * RATE
# What the text tokens end at: `<|endoftext|>`, then `<|startoftranscript|>`, then a token per
# language (99, or 100 in large-v3's vocabulary), then the tasks and the rest.
EOT = 50257
SOT = 50258
# How many tokens a vocabulary has past the languages: the tasks, `<|startoflm|>`,
# `<|startofprev|>`, `<|nospeech|>`, `<|notimestamps|>`, then the timestamps, every 0.02 s to 30.
AFTER = 6 + 1501
# When a window's text is tried again warmer: repeating itself (more than so compressible),
# unsure (its tokens' mean log probability below), as transformers' long-form guide has them.
TEMPERATURES = (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)
COMPRESSION = 1.35
LOGPROB = -1.0
NO_SPEECH = 0.6
LAYER = re.compile(r"model\.(encoder|decoder)\.layers\.(\d+)\.")


def load(path: str, dtype: torch.dtype) -> nn.Module:
    """A speech model's file as transformers' Whisper, in system memory, with its generation
    settings, its family said as `family`."""
    from transformers import WhisperConfig, WhisperForConditionalGeneration

    try:
        sd = load_file(path)
    except Exception as e:
        raise Failed(400, f"It can't be read as a speech model: {e}") from e
    sd = {k if k.startswith(("model.", "proj_out.")) else f"model.{k}": v for k, v in sd.items()}
    embed = sd.get("model.decoder.embed_tokens.weight")
    conv = sd.get("model.encoder.conv1.weight")
    if embed is None or conv is None:
        raise Failed(400, "It isn't Whisper, the speech model JIG runs")
    vocab, width = (int(n) for n in embed.shape)
    languages = vocab - SOT - 1 - AFTER
    if languages not in (99, 100):
        raise Failed(
            400,
            "It's an English-only Whisper (.en), whose vocabulary JIG doesn't have: use the "
            "multilingual one of its size",
        )
    layers = {"encoder": 0, "decoder": 0}
    for k in sd:
        if m := LAYER.match(k):
            layers[m[1]] = max(layers[m[1]], int(m[2]) + 1)
    heads = width // 64
    config = WhisperConfig(
        vocab_size=vocab,
        num_mel_bins=int(conv.shape[1]),
        d_model=width,
        encoder_layers=layers["encoder"],
        decoder_layers=layers["decoder"],
        encoder_attention_heads=heads,
        decoder_attention_heads=heads,
        encoder_ffn_dim=int(sd["model.encoder.layers.0.fc1.weight"].shape[0]),
        decoder_ffn_dim=int(sd["model.decoder.layers.0.fc1.weight"].shape[0]),
        max_source_positions=int(sd["model.encoder.embed_positions.weight"].shape[0]),
        max_target_positions=int(sd["model.decoder.embed_positions.weight"].shape[0]),
        pad_token_id=EOT,
        bos_token_id=EOT,
        eos_token_id=EOT,
        decoder_start_token_id=SOT,
        suppress_tokens=None,
        begin_suppress_tokens=None,
    )
    with torch.device("meta"):
        model = WhisperForConditionalGeneration(config)
    want = model.state_dict()
    sd = {k: v.to(dtype) if v.is_floating_point() else v for k, v in sd.items()}
    # Its output is its token embedding, tied: one tensor, so it's moved and counted once.
    sd.pop("proj_out.weight", None)
    missing, unexpected = model.load_state_dict(sd, strict=False, assign=True)
    model.proj_out.weight = model.model.decoder.embed_tokens.weight
    missing = [k for k in missing if k in want and k != "proj_out.weight"]
    if missing:
        raise Failed(400, f"its file is missing {len(missing)} weights, such as {missing[0]}")
    if unexpected:
        raise Failed(
            400, f"its file has {len(unexpected)} weights the model hasn't, such as {unexpected[0]}"
        )
    model.generation_config = generation(languages)
    size = WHISPER.get((width, layers["encoder"], layers["decoder"]), "")
    if size == "Large" and languages == 100:
        size = "Large v3"
    model.family = f"Whisper {size}".strip()  # type: ignore[attr-defined]
    model.languages = languages  # type: ignore[attr-defined]
    return model.eval().requires_grad_(False)


def generation(languages: int) -> Any:
    """Whisper's generation settings for a multilingual vocabulary of `languages` languages."""
    from transformers import GenerationConfig

    translate = SOT + 1 + languages
    return GenerationConfig(
        decoder_start_token_id=SOT,
        bos_token_id=EOT,
        eos_token_id=EOT,
        pad_token_id=EOT,
        is_multilingual=True,
        lang_to_id={f"<|{c}|>": SOT + 1 + i for i, c in enumerate(CODES[:languages])},
        task_to_id={"translate": translate, "transcribe": translate + 1},
        prev_sot_token_id=translate + 3,
        no_timestamps_token_id=translate + 5,
        max_initial_timestamp_index=50,
        max_length=448,
        suppress_tokens=[*WHISPER_SUPPRESS, SOT, *range(translate, translate + 5)],
        begin_suppress_tokens=[220, EOT],
    )


def read_sound(path: str) -> np.ndarray:
    """A 16 kHz mono 16-bit WAV's samples, from -1 to 1."""
    with wave.open(path, "rb") as w:
        if w.getframerate() != RATE or w.getnchannels() != 1 or w.getsampwidth() != 2:
            raise Failed(400, "The sound wasn't made 16 kHz mono 16-bit")
        raw = w.readframes(w.getnframes())
    return np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0


def transcribe(model: nn.Module, path: str, language: str, on_step: Any) -> dict[str, Any]:
    """The sound in WAV `path` as text in `language` (a code, or empty to tell it), with its
    segments `{start, end, text}` and the language; says how far it's got as `on_step(seconds
    done, seconds in all)`, in whole seconds."""
    from transformers import WhisperFeatureExtractor

    languages = int(getattr(model, "languages", 99))
    if language and language not in CODES[:languages]:
        raise Failed(400, f"This Whisper doesn't know the language {language}")
    sound = read_sound(path)
    seconds = len(sound) / RATE
    if not len(sound):
        return {"text": "", "segments": [], "language": language, "seconds": 0.0}
    weight = next(model.parameters())
    extract = WhisperFeatureExtractor(feature_size=model.config.num_mel_bins)
    long = len(sound) > WINDOW
    features = extract(
        sound,
        sampling_rate=RATE,
        return_tensors="pt",
        return_attention_mask=True,
        **({"truncation": False, "padding": "longest"} if long else {}),
    )
    inputs = features.input_features.to(weight.device, weight.dtype)
    mask = features.attention_mask.to(weight.device)
    if not language:
        found = int(model.detect_language(inputs[:, :, :3000])[0])
        language = CODES[found - SOT - 1]

    whole = math.ceil(seconds)

    def progress(p: torch.Tensor) -> None:
        done, total = (int(v) for v in p[0].tolist())
        on_step(int(seconds * done / max(total, 1)), whole)

    with torch.inference_mode():
        out = model.generate(
            inputs,
            attention_mask=mask,
            language=language,
            task="transcribe",
            return_timestamps=True,
            return_segments=True,
            condition_on_prev_tokens=False,
            temperature=TEMPERATURES,
            compression_ratio_threshold=COMPRESSION,
            logprob_threshold=LOGPROB,
            no_speech_threshold=NO_SPEECH,
            monitor_progress=progress,
        )
    words = tokenizer("whisper")
    segments = []
    for s in out["segments"][0]:
        ids = [int(t) for t in s["tokens"].tolist() if int(t) < EOT]
        said = words.decode(ids)
        if said.strip():
            start, end = float(s["start"]), min(float(s["end"]), seconds)
            segments.append({"start": round(start, 2), "end": round(end, 2), "text": said})
    text = "".join(s["text"] for s in segments).strip()
    for s in segments:
        s["text"] = s["text"].strip()
    on_step(whole, whole)
    return {"text": text, "segments": segments, "language": language, "seconds": seconds}


def step(part: Any, body: dict[str, Any], on_second: Any) -> dict[str, Any]:
    """Transcribe Audio's step on the speech model `body` names (`part` finds it)."""
    p, done = part(body, "model"), {}
    model = p.need("speech_models")
    if isinstance(model, speaking.Speaker):
        raise Failed(400, f"{p.name} is Phonon, which speaks: transcribe with Whisper")
    with measured(done):
        language = str(body.get("language") or "")
        done |= transcribe(model, str(body["sound"]), language, on_second)
    return done
