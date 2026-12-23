"""The PyTorch runtime's worker program (docs/ai/models/image-runtime.md), run by the runtime's
own Python, not the engine's: it imports only the standard library, what the runtime installs, and
its own modules in `serving/`.  It holds the parts loaded (`serving/parts.py`), each a model file's
network by its name, in system memory or on the GPU (`serving/devices.py`), and moves them between
the two as the engine asks, since the engine counts the GPU for every model on this machine
(docs/ai/models/runtime.md#loading-by-demand). The image nodes' steps run on them
(`serving/steps.py`), Sample with the LoRAs it's given beside its model's layers
(`serving/loras.py`) and the ControlNets its conditionings carry (`serving/controlnets.py`) or
VACE's control frames (`serving/vace.py`, which Wan VACE to Video encodes): Sample's progress comes
as a line of JSON a step (VAE Decode's a picture, or a video's latent frame), and when the engine
stops reading, sampling stops. An upscale model is Spandrel's (`serving/upscale.py`), its picture's
progress a line a tile; Restore Faces' faces are found by a face detector and restored by a face
restorer (`serving/faces.py`), a line a face; and Estimate Depth's, Remove Background's and
Segment's pictures go through a depth model (`serving/depth.py`), a background model
(`serving/background.py`) and SAM 2 (`serving/segment.py`), and Canny's, Line Art's, Soft Edge's,
Scribble's and Estimate Pose's are made on the CPU (`serving/preprocess.py`, `serving/soft_edge.py`,
`serving/pose.py`); Transcribe Audio's sound goes through Whisper (`serving/speech.py`), a line a
window, Speak Text's text through Phonon (`serving/speaking.py`), a line a piece, Generate Music's
three steps (`serving/music.py`) and Generate Geometry's (`serving/shapes.py`).
Each step says the most GPU memory it used beyond its part's (`working`,
docs/ai/models/runtime.md#loading-by-demand), and gives back what PyTorch kept after it. It listens
on 127.0.0.1 only, answers only requests with its key (given in its environment, so it isn't in the
process list), and does one thing at a time, as the GPU runs one part at a time."""

import contextlib
import hmac
import json
import os
import sys
import threading
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).with_name("serving")))

import background  # noqa: E402
import depth  # noqa: E402
import faces  # noqa: E402
import loras  # noqa: E402
import music  # noqa: E402
import pose  # noqa: E402
import preprocess  # noqa: E402
import prompts  # noqa: E402
import quant  # noqa: E402
import segment  # noqa: E402
import shapes  # noqa: E402
import soft_edge  # noqa: E402
import speaking  # noqa: E402
import speech  # noqa: E402
import steps  # noqa: E402
import torch  # noqa: E402
import upscale  # noqa: E402
import vace  # noqa: E402
from devices import CPU, DTYPE, GPU, give_back, gpu_name, measured, out_of_memory  # noqa: E402
from networks import Failed  # noqa: E402
from parts import Part  # noqa: E402

KEY = os.environ.pop("JIG_WORKER_KEY", "")
PORT = int(os.environ.pop("JIG_WORKER_PORT", "0"))


class Stopped(Exception):
    """The engine stopped reading: the run was cancelled."""


parts: dict[str, Part] = {}
lock = threading.Lock()


def health() -> dict[str, Any]:
    return {
        "torch": torch.__version__,
        "cuda": torch.version.cuda,
        "gpu": gpu_name(),
    }


def part(body: dict[str, Any], key: str = "name") -> Part:
    found = parts.get(str(body.get(key)))
    if found is None:
        raise Failed(409, f"{body.get(key)} isn't loaded")
    return found


def load(body: dict[str, Any]) -> dict[str, Any]:
    name, path = str(body.get("name") or ""), str(body.get("path") or "")
    if not name or not path:
        raise Failed(400, "Loading takes a part's name and its file's path")
    had = parts.get(name)
    if had is None or had.path != path or had.weight != (body.get("weight") or "stored"):
        parts.pop(name, None)
        give_back()
        try:
            parts[name] = Part(body)
        except OSError as e:
            raise Failed(400, f"Couldn't read {path}: {e.strerror or e}") from e
        except (Failed, quant.Unsupported) as e:
            raise Failed(400, f"Couldn't load {name}: {e}") from e
        except Exception as e:  # safetensors' own, for a file that isn't one, or a network's
            raise Failed(400, f"Couldn't load {name}: {e}") from e
    return parts[name].describe()


def gpu(body: dict[str, Any]) -> dict[str, Any]:
    p = part(body)
    if GPU is None:
        raise Failed(409, "There's no GPU PyTorch can use")
    if p.device != GPU:
        try:
            p.to(GPU)
        except (RuntimeError, TypeError) as e:  # out of memory, or a type the GPU hasn't (MPS's)
            p.to(CPU)
            give_back()
            if out_of_memory(e):
                raise Failed(507, f"The GPU ran out of memory moving {p.name} onto it") from e
            raise Failed(400, f"Couldn't move {p.name} onto the GPU: {e}") from e
    return p.describe()


def cpu(body: dict[str, Any]) -> dict[str, Any]:
    p = part(body)
    if p.device != CPU:
        p.to(CPU)
        give_back()
    return p.describe()


def unload(body: dict[str, Any]) -> dict[str, Any]:
    p = part(body)
    del parts[p.name]
    give_back()
    return p.describe()


def encode(body: dict[str, Any]) -> dict[str, Any]:
    p, done = part(body, "encoder"), {}
    with measured(done):
        text = str(body.get("text") or "")
        done["conditioning"] = prompts.encode(p.module, p.need_family(), text, body["into"])
    return done


def decode(body: dict[str, Any], on_picture: Any) -> dict[str, Any]:
    p, done = part(body, "vae"), {}
    with measured(done):
        latent, into = body["latent"], body["into"]
        done["images"] = steps.decode(p.module, p.need_family(), latent, into, on_picture)
    return done


def encode_image(body: dict[str, Any]) -> dict[str, Any]:
    p, done = part(body, "vae"), {}
    with measured(done):
        size = (int(body["width"]), int(body["height"])) if body.get("width") else None
        done |= steps.encode_image(p.module, body["image"], body["into"], size)
    return done


def vace_context(body: dict[str, Any]) -> dict[str, Any]:
    p, done = part(body, "vae"), {}
    with measured(done):
        made, done["trim"] = vace.context(p.module, body)
        done["context"] = steps.write(body["into"], {"context": made}, {})
    return done


def sample(body: dict[str, Any], on_step: Any) -> dict[str, Any]:
    p, done = part(body, "model"), {}
    nets = {}
    for name in body.get("controlnets") or []:
        net = part({"name": name})
        # A ControlNet, or the VAE one that takes latents encodes its picture with.
        if net.kind not in ("controlnet", "vae"):
            raise Failed(400, f"{name} isn't a ControlNet")
        nets[name] = net.module
    with measured(done), loras.applied(p.module, body.get("loras") or [], DTYPE):
        done |= steps.sample(p.module, p.need_family(), body, body["into"], on_step, nets)
    return done


def upscale_image(body: dict[str, Any], on_tile: Any) -> dict[str, Any]:
    p, done = part(body, "model"), {}
    model = p.need("upscale_models")
    with measured(done):
        done |= upscale.upscale(
            model,
            str(body["image"]),
            str(body["into"]),
            int(body["most"]),
            on_tile,
            out_of_memory,
            give_back,
        )
    return done


def detect_faces(body: dict[str, Any]) -> dict[str, Any]:
    p, done = part(body, "detector"), {}
    detector = p.need("face_detectors")
    with measured(done):
        done |= faces.detect(detector, str(body["image"]), float(body.get("confidence", 0.9)))
    return done


def restore_faces(body: dict[str, Any], on_face: Any) -> dict[str, Any]:
    p, done = part(body, "model"), {}
    model = p.need("face_restorers")
    with measured(done):
        done |= faces.restore(
            model,
            str(body["image"]),
            list(body.get("faces") or []),
            float(body.get("strength", 1.0)),
            str(body["into"]),
            on_face,
        )
    return done


def estimate_depth(body: dict[str, Any]) -> dict[str, Any]:
    p, done = part(body, "model"), {}
    model = p.need("depth_models")
    with measured(done):
        done |= depth.estimate(
            model, str(body["image"]), int(body["width"]), int(body["height"]), str(body["into"])
        )
    return done


def remove_background(body: dict[str, Any]) -> dict[str, Any]:
    p, done = part(body, "model"), {}
    model = p.need("background_models")
    with measured(done):
        done |= background.remove(model, str(body["image"]), int(body["side"]), str(body["into"]))
    return done


def segment_image(body: dict[str, Any]) -> dict[str, Any]:
    p, done = part(body, "model"), {}
    model = p.need("segment_models")
    points, boxes = list(body.get("points") or []), list(body.get("boxes") or [])
    with measured(done):
        done |= segment.segment(model, str(body["image"]), points, boxes, str(body["into"]))
    return done


STREAMED = {"/sample": sample, "/upscale": upscale_image, "/restore_faces": restore_faces}
STREAMED |= {"/transcribe": partial(speech.step, part), "/speak": partial(speaking.step, part)}
STREAMED |= {"/decode": decode, "/music": partial(music.generate, part)}
STREAMED |= {"/music_decode": partial(music.decode, part)}
STREAMED |= {
    "/shape": partial(shapes.generate, part),
    "/shape_decode": partial(shapes.decode, part),
}
# What each streamed step is, said when it fails.
DOING = {"/sample": "Sampling", "/upscale": "Upscaling", "/restore_faces": "Restoring faces"}
DOING |= {"/transcribe": "Transcribing", "/speak": "Speaking", "/decode": "Decoding"}
DOING |= {"/music": "Making music", "/music_decode": "Decoding music"}
DOING |= {"/shape": "Making a shape", "/shape_decode": "Decoding a shape"}
POSTS = {
    "/load": load,
    "/gpu": gpu,
    "/cpu": cpu,
    "/unload": unload,
    "/encode": encode,
    "/encode_image": encode_image,
    "/vace": vace_context,
    "/detect_faces": detect_faces,
    "/depth": estimate_depth,
    "/background": remove_background,
    "/segment": segment_image,
    "/canny": preprocess.canny_step,
    "/line_art": preprocess.line_art_step,
    "/soft_edge": soft_edge.step,
    "/pose": pose.step,
    "/music_prompt": partial(music.prompt, part),
    "/shape_condition": partial(shapes.condition, part),
}


class Handler(BaseHTTPRequestHandler):
    def _answer(self, status: int, value: Any) -> None:
        body = json.dumps(value).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _allowed(self) -> bool:
        given = self.headers.get("Authorization", "").removeprefix("Bearer ")
        if KEY and hmac.compare_digest(given, KEY):
            return True
        self._answer(401, {"error": "This worker answers only JIG"})
        return False

    def do_GET(self) -> None:
        if not self._allowed():
            return
        if self.path == "/health":
            self._answer(200, health())
        elif self.path == "/parts":
            with lock:
                self._answer(200, {"parts": [p.describe() for p in parts.values()]})
        else:
            self._answer(404, {"error": f"There's no {self.path}"})

    def _body(self) -> dict[str, Any]:
        return json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or "{}")

    def do_POST(self) -> None:
        if not self._allowed():
            return
        if self.path in STREAMED:
            self._streamed(STREAMED[self.path])
            return
        do = POSTS.get(self.path)
        if do is None:
            self._answer(404, {"error": f"There's no {self.path}"})
            return
        try:
            body = self._body()
            with lock:
                self._answer(200, do(body))
        except Failed as e:
            self._answer(e.status, {"error": str(e)})
        except json.JSONDecodeError:
            self._answer(400, {"error": "The request isn't JSON"})
        except Exception as e:  # PyTorch's own, said rather than dropping the request
            if out_of_memory(e):
                give_back()
                self._answer(507, {"error": "The GPU ran out of memory: try a smaller picture"})
                return
            self._answer(
                500, {"error": f"{self.path[1:].replace('_', ' ').capitalize()} failed: {e}"}
            )

    def _streamed(self, do: Any) -> None:
        """A step's answer streamed: a line `{"step", "of"}` after each step, picture, tile,
        face, window or piece, the last its result or `{"error"}`; one that can't be written
        stops it."""
        try:
            body = self._body()
        except ValueError:
            self._answer(400, {"error": "The request isn't JSON"})
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True

        def line(value: dict[str, Any]) -> None:
            try:
                self.wfile.write(json.dumps(value).encode() + b"\n")
                self.wfile.flush()
            except OSError as e:
                raise Stopped from e

        try:
            with lock:
                done = do(body, lambda i, n: line({"step": i, "of": n}))
            line(done)
        except Stopped:
            give_back()
        except Failed as e:
            self._last(line, str(e), e.status)
        except Exception as e:  # PyTorch's own, said rather than dropping the request
            if out_of_memory(e):
                give_back()
                self._last(line, "The GPU ran out of memory: try a smaller picture", 507)
                return
            self._last(line, f"{DOING[self.path]} failed: {e}", 500)

    @staticmethod
    def _last(line: Any, error: str, status: int) -> None:
        """A streamed step's error, its last line, unless the engine has stopped reading."""
        with contextlib.suppress(Stopped):
            line({"error": error, "status": status})

    def log_message(self, format: str, *args: Any) -> None:
        pass  # the engine logs what it asks for


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"Listening on {server.server_address[1]}, PyTorch {torch.__version__}", flush=True)
    server.serve_forever()
