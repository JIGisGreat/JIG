"""Speak Text's model (docs/ai/models/sound-and-3d.md#speaking): Phonon, gradium/phonon-31m-en's
`model.safetensors` (Apache 2.0), transformers' network built from its size's configuration
pinned in `configs.py`, never a repository's, so no code of a repository's runs. Its file is as
Gradium's runtime saves it, renamed here as transformers' own conversion renames it, and holds
the Mimi codec's decoder too, which turns what Phonon makes into sound. Its tokenizer is shipped
beside this file (`phonon-tokenizer.json.xz`, Apache 2.0).

The text is spelled out as it's said (`spoken.py`), cut into pieces of at most 50 tokens at the
ends of sentences, or of clauses in a long one, as transformers' Pocket TTS processor cuts it,
and each piece is spoken in turn in the voice given (an embedding of 125 frames, from
gradium/phonon-voices), the pieces' sound joined into a 24 kHz mono WAV."""

from __future__ import annotations

import re
import wave
from pathlib import Path
from typing import Any

import torch
from configs import PHONON
from devices import measured
from networks import Failed, needs, tokenizer
from safetensors import safe_open
from safetensors.torch import load_file
from spoken import spoken
from torch import nn

RATE = 24000
# The samples a frame of Phonon's is, 12.5 frames a second.
FRAME = 1920
EMBED = "flow_lm.condition_provider.conditioners.transcript_in_segment.embed.weight"
LAYER = re.compile(r"flow_lm\.transformer\.layers\.(\d+)\.")
# The tokens of the voice's frames, and the one sound starts after.
PROMPT, BOS, PAD = 5, 4, 3
# Where a piece may be cut: after a sentence ends, and in a long one after a clause.
SENTENCE_ENDS = (".", "!", "...", "?")
CLAUSE_ENDS = (",", ";", ":")
MOST_TOKENS = 50
# How many frames follow the end of speech: more after a short piece, as Gradium's processor
# config has it, so a word or two isn't cut off.
SHORT_WORDS = 4
AFTER, AFTER_SHORT = 1, 3
# Kept in fp32 whatever the rest is, as transformers keeps them.
FP32 = ("latent_mean", "latent_std", "freqs")
# The training's alone, which Gradium's file hasn't.
TRAINING = ("loss_weighting.", "latent_stats_num_updates")

COND = r"^flow_lm\.condition_provider\.conditioners\."
LAYERS = r"^flow_lm\.transformer\.layers\.(\d+)\."
NET = r"^flow_lm\.flow_net\."
# Gradium's names as transformers' conversion maps them (conversion_mapping.py's
# "gradium_phonon_tts"), each fused attention projection split after.
RENAMES = [
    (COND + r"transcript_in_segment\.embed\.", "model.embed_tokens."),
    (COND + r"speaker_wavs\.output_proj\.", "model.audio_prompt_proj."),
    (COND + r"num_speakers\.embed\.", "model.num_speakers_embed."),
    (COND + r"num_speakers\.output_proj\.", "model.num_speakers_proj."),
    (COND + r"duration_delta\.output_proj\.", "model.duration_delta_proj."),
    (r"^flow_lm\.input_linear\.", "model.audio_latent_proj."),
    (r"^flow_lm\.bos_emb", "model.bos_latent"),
    (r"^flow_lm\.emb_mean", "latent_mean"),
    (r"^flow_lm\.emb_std", "latent_std"),
    (r"^flow_lm\.out_norm\.", "model.norm."),
    (r"^flow_lm\.out_eos\.", "eos_head."),
    (LAYERS + r"self_attn\.in_proj\.", r"model.layers.\1.self_attn.in_proj."),
    (LAYERS + r"self_attn\.out_proj\.", r"model.layers.\1.self_attn.o_proj."),
    (LAYERS + r"linear1\.", r"model.layers.\1.mlp.fc1."),
    (LAYERS + r"linear2\.", r"model.layers.\1.mlp.fc2."),
    (LAYERS + r"norm1\.", r"model.layers.\1.input_layernorm."),
    (LAYERS + r"norm2\.", r"model.layers.\1.post_attention_layernorm."),
    (NET + r"time_embed\.(\d+)\.freqs", r"flow_head.timestep_embeddings.\1.freqs"),
    (NET + r"time_embed\.(\d+)\.mlp\.0\.", r"flow_head.timestep_embeddings.\1.fc1."),
    (NET + r"time_embed\.(\d+)\.mlp\.2\.", r"flow_head.timestep_embeddings.\1.fc2."),
    (NET + r"time_embed\.(\d+)\.mlp\.3\.alpha", r"flow_head.timestep_embeddings.\1.norm.weight"),
    (NET + r"cond_embed\.", "flow_head.cond_proj."),
    (NET + r"input_proj\.", "flow_head.input_proj."),
    (NET + r"res_blocks\.(\d+)\.in_ln\.", r"flow_head.layers.\1.norm."),
    (NET + r"res_blocks\.(\d+)\.mlp\.0\.", r"flow_head.layers.\1.fc1."),
    (NET + r"res_blocks\.(\d+)\.mlp\.2\.", r"flow_head.layers.\1.fc2."),
    (NET + r"res_blocks\.(\d+)\.adaLN_modulation\.1\.", r"flow_head.layers.\1.adaln_proj."),
    (NET + r"final_layer\.linear\.", "flow_head.final_layer.proj."),
    (NET + r"final_layer\.adaLN_modulation\.1\.", "flow_head.final_layer.adaln_proj."),
]
# The codec's, as transformers' Pocket TTS audio tokenizer names them.
CODEC = [
    (r"^mimi\.decoder\.model\.(\d+)\.convtr\.", r"decoder.decoder_seanet.layers.\1.conv."),
    (r"^mimi\.decoder\.model\.", "decoder.decoder_seanet.layers."),
    (
        r"^mimi\.decoder_transformer\.transformer\.layers\.(\d+)\.",
        r"decoder.decoder_transformer.layers.\1.",
    ),
    (r"^mimi\.quantizer\.output_proj\.", "latent_proj."),
    (r"^mimi\.upsample\.convtr\.convtr\.", "decoder.upsample.conv."),
]
CODEC_LAYER = (
    ("linear1.", "mlp.fc1."),
    ("linear2.", "mlp.fc2."),
    ("norm1.", "input_layernorm."),
    ("norm2.", "post_attention_layernorm."),
    ("layer_scale_1.", "self_attn_layer_scale."),
    ("layer_scale_2.", "mlp_layer_scale."),
    ("self_attn.out_proj.", "self_attn.o_proj."),
)


class Speaker(nn.Module):
    """Phonon and the codec that makes its frames sound, moved and counted as one part."""

    def __init__(self, flow: nn.Module, codec: nn.Module, family: str) -> None:
        super().__init__()
        self.flow = flow
        self.codec = codec
        self.family = family


def _renamed(key: str, rules: list[tuple[str, str]]) -> str | None:
    for old, new in rules:
        out, n = re.subn(old, new, key)
        if n:
            return out
    return None


def _rope(w: torch.Tensor, heads: int) -> torch.Tensor:
    """A query's or key's rows from interleaved RoPE pairs to halves, as transformers rotates."""
    n = w.shape[0]
    return w.view(heads, n // heads // 2, 2, -1).transpose(1, 2).reshape(n, -1)


def _split(sd: dict[str, torch.Tensor], heads: int) -> dict[str, torch.Tensor]:
    """Each fused attention projection as transformers' query, key and value."""
    out = {}
    for k, v in sd.items():
        if not k.endswith("self_attn.in_proj.weight"):
            out[k] = v
            continue
        q, key, value = v.chunk(3)
        at = k[: -len("in_proj.weight")]
        out |= {at + "q_proj.weight": _rope(q, heads), at + "k_proj.weight": _rope(key, heads)}
        out[at + "v_proj.weight"] = value
    return out


def convert(raw: dict[str, torch.Tensor], heads: int) -> tuple[dict, dict]:
    """Gradium's file as transformers' Phonon and codec, by their names."""
    flow, codec = {}, {}
    for k, v in raw.items():
        if (name := _renamed(k, RENAMES)) is not None:
            flow[name] = v
        elif (name := _renamed(k, CODEC)) is not None:
            if ".decoder_transformer." in name:
                for old, new in CODEC_LAYER:
                    name = name.replace(old, new)
            codec[name] = v
    return _split(flow, heads), _split(codec, heads)


def _loaded(model: nn.Module, sd: dict[str, torch.Tensor], what: str) -> None:
    missing, unexpected = model.load_state_dict(sd, strict=False)
    missing = [k for k in missing if not k.startswith(TRAINING)]
    if missing:
        raise Failed(400, f"its {what} is missing {len(missing)} weights, such as {missing[0]}")
    if unexpected:
        raise Failed(400, f"its {what} has {len(unexpected)} weights it hasn't: {unexpected[0]}")


def load(path: str, dtype: torch.dtype) -> nn.Module:
    """A speech model's file as Phonon and its codec, in system memory, its family said as
    `family`; the codec stays in fp32, as Gradium stores it."""
    needs("transformers", "GradiumPhononTTSForConditionalGeneration")
    from transformers import (
        GradiumPhononTTSConfig,
        GradiumPhononTTSForConditionalGeneration,
        PocketTTSAudioTokenizerConfig,
        PocketTTSAudioTokenizerModel,
    )

    try:
        raw = load_file(path)
    except Exception as e:
        raise Failed(400, f"It can't be read as a speech model: {e}") from e
    if EMBED not in raw:
        raise Failed(400, "It isn't Phonon as Gradium saves it, the speech model JIG speaks with")
    width = int(raw[EMBED].shape[1])
    layers = 1 + max(int(m[1]) for k in raw if (m := LAYER.match(k)))
    if (c := PHONON.get((width, layers))) is None:
        raise Failed(
            400, f"It's a Phonon of a size JIG doesn't run ({width} wide, {layers} layers)"
        )
    flow_sd, codec_sd = convert(raw, c["heads"])
    if not codec_sd:
        raise Failed(400, "Its file has no Mimi decoder: use Gradium's own model.safetensors")
    flow = GradiumPhononTTSForConditionalGeneration(
        GradiumPhononTTSConfig(
            vocab_size=c["vocab"],
            hidden_size=width,
            num_hidden_layers=layers,
            num_attention_heads=c["heads"],
            num_key_value_heads=c["heads"],
            head_dim=width // c["heads"],
            intermediate_size=c["ffn"],
            hidden_act="gelu",
            pad_token_id=PAD,
            audio_bos_token_id=BOS,
            audio_prompt_token_id=PROMPT,
            num_speakers=1,
            flow_head_config={
                "hidden_size": c["flow"][0],
                "num_hidden_layers": c["flow"][1],
                "condition_dim": width,
            },
        )
    )
    _loaded(flow, flow_sd, "network")
    codec = PocketTTSAudioTokenizerModel(PocketTTSAudioTokenizerConfig(encoder_config=None))
    _loaded(codec, codec_sd, "codec")
    flow.to(dtype)
    for name, buffer in list(flow.named_buffers()):
        if name.endswith(FP32):
            owner, _, attr = name.rpartition(".")
            setattr(flow.get_submodule(owner) if owner else flow, attr, buffer.float())
    speaker = Speaker(flow, codec, f"Phonon {c['size']}")
    return speaker.eval().requires_grad_(False)


def is_phonon(path: str) -> bool:
    """Whether a speech model's file is Phonon's, by its header, rather than Whisper's."""
    try:
        with safe_open(path, "pt") as f:
            return EMBED in f.keys()  # noqa: SIM118
    except Exception:  # read again by the loader, which says why it can't be
        return False


def read_voice(path: str) -> torch.Tensor:
    """A voice's embedding (`speaker_wavs`, 1 × 512 × frames) as frames × 512."""
    try:
        wavs = load_file(path)["speaker_wavs"]
    except Exception as e:
        raise Failed(400, f"The voice can't be read: {e}") from e
    if wavs.ndim != 3 or wavs.shape[1] != 512:
        raise Failed(400, f"The voice is {list(wavs.shape)}, not 1 × 512 × frames")
    return wavs[0].T.float()


def pieces(words: Any, text: str) -> list[str]:
    """`text` cut into pieces of at most `MOST_TOKENS` tokens at sentences' ends, a sentence
    longer than that after its clauses, the pieces then joined while they fit."""
    ids = words.encode(text, add_special_tokens=False).ids
    sentence = {words.token_to_id(t) for t in SENTENCE_ENDS} - {None}
    clause = {words.token_to_id(t) for t in CLAUSE_ENDS} - {None}

    def cut(tokens: list[int], ends: set[int]) -> list[list[int]]:
        starts = [0] + [
            i for i in range(1, len(tokens)) if tokens[i - 1] in ends and tokens[i] not in ends
        ]
        return [tokens[a:b] for a, b in zip(starts, [*starts[1:], len(tokens)], strict=True)]

    parts: list[list[int]] = []
    for s in cut(ids, sentence):
        parts += cut(s, clause) if len(s) > MOST_TOKENS else [s]
    out, now, count = [], "", 0
    for part in parts:
        if now and count + len(part) > MOST_TOKENS:
            out.append(now.strip())
            now, count = "", 0
        now = f"{now} {words.decode(part)}" if now else words.decode(part)
        count += len(part)
    if now.strip():
        out.append(now.strip())
    return out


def speak(
    model: nn.Module, text: str, voice: str, seed: int, into: str, on_step: Any
) -> dict[str, Any]:
    """`text` said in `voice` (a voice's file) as a WAV in folder `into`, the same each time for
    the same `seed`; says each piece as it's spoken, `on_step(pieces done, pieces in all)`."""
    from transformers import GenerationConfig

    words = tokenizer("phonon")
    said = pieces(words, spoken(text))
    if not said:
        raise Failed(400, "There's no text to speak")
    frames = read_voice(voice)
    flow, codec = model.flow, model.codec
    device = next(flow.parameters()).device
    settings = GenerationConfig(
        do_sample=True,
        temperature=0.3,
        eos_threshold=4.0,
        num_flow_steps=1,
        min_frames_before_eos=0,
        pad_token_id=PAD,
        return_dict_in_generate=True,
    )
    prompt = frames[None].to(device)
    prompt_mask = torch.ones(1, len(frames), dtype=torch.long, device=device)
    torch.manual_seed(seed)
    sound = []
    on_step(0, len(said))
    for i, piece in enumerate(said):
        ids = [PROMPT] * len(frames) + words.encode(piece, add_special_tokens=False).ids + [BOS]
        tokens = torch.tensor([ids], device=device)
        after = AFTER_SHORT if len(piece.split()) <= SHORT_WORDS else AFTER
        with torch.inference_mode():
            out = flow.generate(
                input_ids=tokens,
                attention_mask=torch.ones_like(tokens),
                audio_prompt_latents=prompt,
                audio_prompt_latents_mask=prompt_mask,
                frames_after_eos=torch.tensor([after], device=device),
                generation_config=settings,
            )
            latents = out.audio_latents.to(next(codec.parameters()).dtype)
            heard = codec.decode(latents).audio_values[0, 0]
        n = int(out.audio_latents_mask[0].sum()) * FRAME
        sound.append(heard[:n].float().cpu())
        on_step(i + 1, len(said))
    samples = (torch.cat(sound).clamp(-1, 1) * 32767).round().to(torch.int16).numpy()
    path = Path(into) / "speech.wav"
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(samples.astype("<i2").tobytes())
    return {"sound": str(path), "seconds": len(samples) / RATE, "pieces": len(said)}


def step(part: Any, body: dict[str, Any], on_piece: Any) -> dict[str, Any]:
    """Speak Text's step on the speech model `body` names (`part` finds it)."""
    p, done = part(body, "model"), {}
    model = p.need("speech_models")
    if not isinstance(model, Speaker):
        raise Failed(400, f"{p.name} is Whisper, which transcribes: speak with Phonon")
    with measured(done):
        text, voice, into = str(body["text"]), str(body["voice"]), str(body["into"])
        done |= speak(model, text, voice, int(body.get("seed") or 0), into, on_piece)
    return done
