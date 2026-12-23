"""A stand-in for PyTorch's worker program (`serve.py`, which needs PyTorch), run by the tests'
Python: parts "loaded" as their files' sizes, on a GPU named in its environment's FAKE_GPU (none
without), which runs out of memory for a part named "huge"; and the image nodes' steps, which write
small files where the real one writes conditionings, latents and pictures, VAE Decode saying it took
1 GB (two pictures, or a video's frames a picture each, a line each), and running out of memory for
a VAE named "tight" beside another part; and Upscale Image, a 2× ESRGAN's, in two tiles, its picture
resized; Restore Faces, two faces found in a picture whose first pixel isn't black, each "restored"
as a green pixel; Estimate Depth, a grey picture of the picture's size, its first pixel the size it
was seen at; Canny and Line Art, needing no part, a grey picture each, its first pixel the
thresholds' sum or the width seen at, over 8, Line Art's white for a model file saying "coarse", and
Soft Edge's and Scribble's next pixels Safe plus twice Scribble and the model file's first byte;
Estimate Pose, a colour picture, its first pixel the parts shown, the lines' side over 8 and its
models' first bytes, and one person at its nose; Remove Background, its left half kept and its
mask's first pixel the side it was seen at, over 8; Segment, white in each box; Transcribe Audio,
its sound's length and rate said as the text, in a segment a second, the language given or else
"fr"; Speak Text, a sentence a piece and a tenth of a second of silence a word, at 24 kHz; and
Generate Music's and Generate Geometry's steps (`worker_steps.py`). `parts` makes the operations
over it, with image model files of a family each folder's kind JIG runs (Phonon for a speech model
named so, ACE-Step's for a text encoder or VAE named for "ace", TripoSG's for a VAE named for
"tripo", Wan 2.1's for a file named for Wan or umT5, and 2.2's for one named for Wan 2.2, "wan22",
and VACE's 1.3B for one named for VACE); a Wan VAE encodes a picture as a video of one frame, at
the size it's given, and Wan VACE to Video's control frames as a tensor of what it was given."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import worker_steps
from helpers import make_ops
from test_image_files import make_safetensors
from wan_files import WAN, WAN22, WAN_VACE
from worker_headers import HEADERS

from jig.runtimes.pytorch import worker

SERVE = """
import hashlib, http.server, io, json, os, struct, wave
from PIL import Image
key, port = os.environ.pop("JIG_WORKER_KEY"), int(os.environ.pop("JIG_WORKER_PORT"))
gpu = os.environ.get("FAKE_GPU") or None
parts = {}
asked = []

def keep(folder, data):
    found = hashlib.sha256(data).hexdigest()[:16]
    with open(os.path.join(folder, found + ".safetensors"), "wb") as f:
        f.write(data)
    return found

# A conditioning's file as the worker writes it, the text's bytes as its tensor.
def conditioning(text, encoder):
    data = text.encode() or b" "
    header = {"__metadata__": {"encoder": encoder or ""},
              "conditioning": {"dtype": "U8", "shape": [len(data)], "data_offsets": [0, len(data)]}}
    made = json.dumps(header).encode()
    return struct.pack("<Q", len(made)) + made + data

class Handler(http.server.BaseHTTPRequestHandler):
    def answer(self, status, value):
        body = json.dumps(value).encode()
        self.send_response(status)
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Authorization") != "Bearer " + key:
            return self.answer(401, {"error": "no"})
        if self.path == "/health":
            return self.answer(200, {"torch": "2", "cuda": None, "gpu": gpu})
        if self.path == "/asked":
            return self.answer(200, {"asked": asked})
        self.answer(200, {"parts": list(parts.values())})

    def do_POST(self):
        if self.headers.get("Authorization") != "Bearer " + key:
            return self.answer(401, {"error": "no"})
        got = json.loads(self.rfile.read(int(self.headers["content-length"])))
        asked.append([self.path, got])
        steps = {"/encode": "encoder", "/sample": "model", "/decode": "vae", "/encode_image": "vae",
                 "/vace": "vae",
                 "/upscale": "model", "/detect_faces": "detector", "/restore_faces": "model",
                 "/depth": "model", "/background": "model", "/segment": "model",
                 "/transcribe": "model", "/speak": "model", "/music_prompt": "encoder",
                 "/music": "model", "/music_decode": "vae", "/shape_condition": "encoder",
                 "/shape": "model", "/shape_decode": "vae"}
        if self.path in ("/canny", "/line_art", "/soft_edge", "/pose"):
            return getattr(self, self.path[1:])(got)
        if self.path in steps:
            name = got[steps[self.path]]
            if name not in parts or parts[name]["device"] != ("gpu" if gpu else "cpu"):
                return self.answer(409, {"error": name + " isn't ready"})
            return getattr(self, self.path[1:])(got)
        name = got["name"]
        if self.path == "/load":
            size = os.path.getsize(got["path"])
            if got.get("weight") == "fp8":
                size //= 2
            parts[name] = {"name": name, "path": got["path"], "size": size, "device": "cpu",
                           "weight": got.get("weight"), "family": got.get("family")}
            if got.get("kind") == "upscale_models":
                parts[name] |= {"architecture": "ESRGAN", "scale": 2}
            if got.get("kind") in ("face_restorers", "face_detectors"):
                parts[name] |= {"architecture": "GFPGAN" if "models" in got["kind"] else "YuNet"}
            if got.get("kind") == "depth_models":
                parts[name] |= {"architecture": "Depth Anything V2 Small"}
            if got.get("kind") == "background_models":
                parts[name] |= {"architecture": "BiRefNet Swin-L"}
            if got.get("kind") == "segment_models":
                parts[name] |= {"architecture": "SAM 2 Tiny"}
            if got.get("kind") == "speech_models":
                said = "Phonon 31M" if "phonon" in name else "Whisper Tiny"
                parts[name] |= {"architecture": said}
        elif name not in parts:
            return self.answer(404, {"error": name + " isn't loaded"})
        elif self.path == "/gpu":
            # A snug one fits only with no other part on the GPU.
            snug = "snug" in name and any(p["device"] == "gpu" for p in parts.values())
            if "huge" in name or snug:
                return self.answer(507, {"error": "The GPU ran out of memory"})
            parts[name]["device"] = "gpu"
        elif self.path == "/cpu":
            parts[name]["device"] = "cpu"
        elif self.path == "/unload":
            return self.answer(200, parts.pop(name))
        self.answer(200, parts[name])

    def encode(self, got):
        made = conditioning(got["text"], parts[got["encoder"]]["family"])
        self.answer(200, {"conditioning": keep(got["into"], made)})

    def sample(self, got):
        self.send_response(200)
        self.send_header("Connection", "close")
        self.end_headers()
        n = len(got["sigmas"]) - 1
        for i in range(1, n + 1):
            self.wfile.write(json.dumps({"step": i, "of": n}).encode() + b"\\n")
        if got["sampler"] == "heun":
            self.wfile.write(b'{"error": "It went wrong"}\\n')
            return
        said = [got["seed"], got["sigmas"], got["latent"], got["loras"], got.get("frames", 1)]
        said += [got.get("start"), got.get("controlnets"), got.get("trim")]
        for name in got.get("controlnets") or []:
            if parts.get(name, {}).get("device") != ("gpu" if gpu else "cpu"):
                self.wfile.write(json.dumps({"error": name + " isn't ready"}).encode() + b"\\n")
                return
        said = json.dumps(said).encode()
        done = {"latent": keep(got["into"], said), "denoised": keep(got["into"], b"d" + said)}
        done["working"] = 2**24 if got.get("controlnets") else 2**23
        self.wfile.write(json.dumps(done).encode() + b"\\n")

    def decode(self, got):
        if "tight" in got["vae"] and any(
            p["device"] == "gpu" for n, p in parts.items() if n != got["vae"]
        ):
            return self.answer(507, {"error": "The GPU ran out of memory: try a smaller picture"})
        with open(got["latent"], "rb") as f:
            made = f.read()
        frames = json.loads(made)[4] if made.startswith(b"[") else 1
        self.send_response(200)
        self.send_header("Connection", "close")
        self.end_headers()
        out, n = [], frames if frames > 1 else 2
        for i in range(n):
            path = os.path.join(got["into"], f"{i}.png")
            Image.new("RGB", (16, 16), (i * 20 % 256, 0, 0)).save(path)
            out.append(path)
            self.wfile.write(json.dumps({"step": i + 1, "of": n}).encode() + b"\\n")
        self.wfile.write(json.dumps({"images": out, "working": 2**30}).encode() + b"\\n")

    def encode_image(self, got):
        with Image.open(got["image"]) as im:
            w, h = im.width // 16 * 16, im.height // 16 * 16
        w, h = got.get("width", w), got.get("height", h)
        found = keep(got["into"], got["image"].encode())
        video = {"frames": 1} if "wan" in got["vae"] else {}
        self.answer(200, {"latent": found, "width": w, "height": h, **video})

    # Wan VACE to Video's context, a tensor of what it was given, and a reference picture's frame.
    def vace(self, got):
        data = json.dumps([got["frames"], got["masks"], got["length"], got["width"]]).encode()
        header = {"context": {"dtype": "U8", "shape": [len(data)], "data_offsets": [0, len(data)]}}
        made = json.dumps(header).encode()
        made = struct.pack("<Q", len(made)) + made + data
        self.answer(200, {"context": keep(got["into"], made), "trim": int(bool(got["reference"]))})

    def upscale(self, got):
        self.send_response(200)
        self.send_header("Connection", "close")
        self.end_headers()
        with Image.open(got["image"]) as im:
            w, h = im.width * 2, im.height * 2
            if w * h > got["most"]:
                self.wfile.write(json.dumps({"error": "Too many pixels", "status": 400}).encode())
                return
            for i in (1, 2):
                self.wfile.write(json.dumps({"step": i, "of": 2}).encode() + b"\\n")
            path = os.path.join(got["into"], "up.png")
            im.resize((w, h)).save(path)
        done = {"image": path, "width": w, "height": h, "working": 2**28}
        self.wfile.write(json.dumps(done).encode() + b"\\n")

    def detect_faces(self, got):
        with Image.open(got["image"]) as im:
            seen = im.convert("RGB").getpixel((0, 0)) != (0, 0, 0)
        face = {"box": [1, 1, 3, 3], "points": [[1, 1]] * 5, "score": got["confidence"]}
        self.answer(200, {"faces": [face, face] if seen else [], "working": 2**20})

    def restore_faces(self, got):
        self.send_response(200)
        self.send_header("Connection", "close")
        self.end_headers()
        n = len(got["faces"])
        with Image.open(got["image"]) as im:
            made = im.convert("RGB")
        for i in range(1, n + 1):
            made.putpixel((i, 0), (0, 255, 0))
            self.wfile.write(json.dumps({"step": i, "of": n}).encode() + b"\\n")
        path = os.path.join(got["into"], "faces.png")
        made.save(path)
        done = {"image": path, "width": made.width, "height": made.height, "faces": n}
        self.wfile.write(json.dumps(done).encode() + b"\\n")

    def depth(self, got):
        with Image.open(got["image"]) as im:
            made = Image.new("L", im.size, 128)
        made.putpixel((0, 0), got["width"] // 14)
        path = os.path.join(got["into"], "depth.png")
        made.save(path)
        self.answer(200, {"image": path, "width": made.width, "height": made.height,
                          "working": 2**20})

    def canny(self, got):
        # Its first pixel the thresholds' sum, over 8.
        with Image.open(got["image"]) as im:
            made = Image.new("L", im.size, 0)
        made.putpixel((0, 0), (got["low"] + got["high"]) // 8)
        path = os.path.join(got["into"], "edges.png")
        made.save(path)
        self.answer(200, {"image": path, "width": made.width, "height": made.height})

    def line_art(self, got):
        # Its first pixel the side it was seen at, over 8; white for the coarse model.
        with open(got["model"], "rb") as f:
            coarse = f.read() == b"coarse"
        with Image.open(got["image"]) as im:
            made = Image.new("L", im.size, 255 if coarse else 0)
        made.putpixel((0, 0), got["width"] // 8)
        path = os.path.join(got["into"], "lines.png")
        made.save(path)
        self.answer(200, {"image": path, "width": made.width, "height": made.height})

    def soft_edge(self, got):
        # Its first pixel the side it was seen at, over 8, its second 1 for Safe and 2 for
        # Scribble; its third the model file's first byte.
        with open(got["model"], "rb") as f:
            first = f.read(1)[0]
        with Image.open(got["image"]) as im:
            made = Image.new("L", im.size, 0)
        made.putpixel((0, 0), got["width"] // 8)
        made.putpixel((1, 0), got["safe"] + 2 * got["scribble"])
        made.putpixel((2, 0), first)
        path = os.path.join(got["into"], "edges.png")
        made.save(path)
        self.answer(200, {"image": path, "width": made.width, "height": made.height})

    def pose(self, got):
        # Its first pixel the body, hands and face shown (1, 2 and 4), the lines' resolution
        # over 8, and the two model files' first bytes, summed; one person found, at the nose.
        first = 0
        for model in (got["detector"], got["model"]):
            with open(model, "rb") as f:
                first += f.read(1)[0]
        with Image.open(got["image"]) as im:
            made = Image.new("RGB", im.size)
        shown = got["body"] + 2 * got["hands"] + 4 * got["face"]
        made.putpixel((0, 0), (shown, got["drawn"] // 8, first % 256))
        path = os.path.join(got["into"], "pose.png")
        made.save(path)
        pose = {"people": [{"pose_keypoints_2d": [1.5, 2.5, 0.9]}],
                "canvas_width": made.width, "canvas_height": made.height}
        self.answer(200, {"image": path, "width": made.width, "height": made.height,
                          "pose": pose})

    def background(self, got):
        with Image.open(got["image"]) as im:
            cut = im.convert("RGBA")
        mask = Image.new("L", cut.size, 0)
        mask.paste(255, (0, 0, cut.width // 2, cut.height))
        mask.putpixel((0, 0), got["side"] // 8)
        cut.putalpha(mask)
        paths = [os.path.join(got["into"], n) for n in ("cut.png", "mask.png")]
        cut.save(paths[0])
        mask.save(paths[1])
        self.answer(200, {"image": paths[0], "mask": paths[1], "width": cut.width,
                          "height": cut.height, "working": 2**20})

    def segment(self, got):
        # White in each box, as given from the top left; the first pixel says how many points.
        with Image.open(got["image"]) as im:
            cut = im.convert("RGBA")
        mask = Image.new("L", cut.size, 0)
        for b in got["boxes"]:
            mask.paste(255, tuple(int(v) for v in b))
        mask.putpixel((0, 0), len(got["points"]))
        cut.putalpha(mask)
        paths = [os.path.join(got["into"], n) for n in ("cut.png", "mask.png")]
        cut.save(paths[0])
        mask.save(paths[1])
        self.answer(200, {"image": paths[0], "mask": paths[1], "width": cut.width,
                          "height": cut.height, "working": 2**20})

    def transcribe(self, got):
        with wave.open(got["sound"], "rb") as w:
            rate, channels, n = w.getframerate(), w.getnchannels(), w.getnframes()
        seconds = max(1, round(n / rate))
        segments = [{"start": float(i), "end": float(i + 1), "text": f"second {i}"}
                    for i in range(seconds)]
        done = {"text": f"{n / rate:.1f} s at {rate} Hz, {channels} channel", "segments": segments,
                "language": got["language"] or "fr", "working": 2**20}
        self.streamed(seconds, done)

    def speak(self, got):
        os.stat(got["voice"])
        sentences = [t for t in got["text"].split(". ") if t.strip()]
        path = os.path.join(got["into"], "speech.wav")
        samples = 2400 * len(got["text"].split())
        with wave.open(path, "wb") as w:
            w.setparams((1, 2, 24000, 0, "NONE", ""))
            w.writeframes(bytes(2 * samples))
        done = {"sound": path, "seconds": samples / 24000, "pieces": len(sentences),
                "working": 2**20}
        self.streamed(len(sentences), done)

    def streamed(self, n, done):
        self.send_response(200)
        self.send_header("Connection", "close")
        self.end_headers()
        for i in range(n + 1):
            self.wfile.write(json.dumps({"step": i, "of": n}).encode() + b"\\n")
        self.wfile.write(json.dumps(done).encode() + b"\\n")

    def log_message(self, *args):
        pass

http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
""".replace("    def streamed(self", worker_steps.STEPS + "    def streamed(self")


def parts(tmp_path: Path, monkeypatch, files: dict[str, int], card: str | None = "GPU") -> Any:
    """The operations, with PyTorch installed with the stand-in worker on a GPU named `card`
    (none for None), and image model `files` of their sizes."""
    folder = tmp_path / "data/runtimes/pytorch"
    (folder / "bin").mkdir(parents=True)
    (folder / "bin/python").symlink_to(sys.executable)
    (folder / "runtime.json").write_text(json.dumps({"build": "2", "label": "CPU"}))
    program = tmp_path / "serve.py"
    program.write_text(SERVE)
    monkeypatch.setattr(worker, "SERVE", program)
    monkeypatch.setattr(worker, "START_TIMEOUT", 20.0)
    for name, size in files.items():
        f = tmp_path / "data/models" / name
        f.parent.mkdir(parents=True, exist_ok=True)
        with f.open("wb") as out:
            kind = "phonon" if "phonon" in name else name.partition("/")[0]
            for named in ("ace", "tripo"):
                kind = f"{named}_{kind}" if named in name and f"{named}_{kind}" in HEADERS else kind
            wan = WAN22 if "wan22" in name else WAN_VACE if "vace" in name else WAN
            header = wan[kind] if "wan" in name or "umt5" in name else HEADERS[kind]
            out.write(make_safetensors(header, data=0))
            out.truncate(max(size, out.tell()))
    ops = make_ops(tmp_path)
    monkeypatch.setattr(ops.pytorch, "environ", lambda: {"FAKE_GPU": card or ""})
    return ops


async def asked(ops: Any) -> list[list[Any]]:
    """What the stand-in was asked, each request's path and body, in order."""
    assert ops.pytorch.worker is not None
    return (await ops.pytorch.worker.ask("/asked"))["asked"]
