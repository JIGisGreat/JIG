# Written after DWPose's ControlNet preprocessor (github.com/IDEA-Research/DWPose,
# `ControlNet-v1-1-nightly/annotator/dwpose`), whose licence names no copyright holder of its own
# (it carries MMPose's, Copyright 2018-2020 Open-MMLab).
#
# Licensed under the Apache License, Version 2.0 (the "License"); you may not use this file except
# in compliance with the License. You may obtain a copy of the License at
# http://www.apache.org/licenses/LICENSE-2.0 (and in `dwpose.LICENSE`, beside this file). Unless
# required by applicable law or agreed to in writing, software distributed under the License is
# distributed on an "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or
# implied. See the License for the specific language governing permissions and limitations under the
# License.
#
# Modified by JIG: its detector's boxes, the crops, the points read from RTMPose's SimCC answers and
# the drawing written again as JIG's own, on OpenCV's DNN rather than ONNX Runtime.

"""Estimate Pose (docs/ai/models/controlnets.md#preprocessing): the people in a picture by DWPose
(Apache-2.0), its YOLOX person detector and its RTMPose model's 133 whole-body points, both ONNX
files run by OpenCV's DNN as YuNet is, so no code of theirs runs: the boxes, the crops and the
points read from the model's SimCC answers are JIG's own, as DWPose's ControlNet preprocessor makes
them. Drawn as OpenPose's stick figure, with its body, hands and face, at the picture's size, its
lines as thick as ControlNet's on a picture `resolution` on its shorter side; and the points as
OpenPose's JSON. On the CPU, the networks kept once they're read."""

from __future__ import annotations

import colorsys
import math
from typing import Any

import numpy as np
from networks import Failed, needs
from preprocess import rgb, saved

# The networks read, by their file.
nets: dict[str, Any] = {}

DETECTOR, POSE = (640, 640), (288, 384)  # what each network sees, width × height
STRIDES = (8, 16, 32)
# A person's least score, how much two boxes overlap before the fainter is dropped, and a
# point's least score to be drawn.
PERSON, OVERLAP, SHOWN = 0.3, 0.45, 0.3
# RTMPose's crop round a person's box, and its picture's mean and spread, red first.
PADDING = 1.25
MEAN, STD = np.array([123.675, 116.28, 103.53]), np.array([58.395, 57.12, 57.375])
SIMCC_SPLIT = 2.0
# COCO-WholeBody's 17 body points as OpenPose's 18, its neck between the shoulders.
OPENPOSE = (0, 17, 6, 8, 10, 5, 7, 9, 12, 14, 16, 11, 13, 15, 2, 1, 4, 3)
FACE, LEFT, RIGHT = slice(23, 91), slice(91, 112), slice(112, 133)
# OpenPose's limbs, by its points, each in its colour (red first), as ControlNet draws them.
LIMBS = (
    (1, 2), (1, 5), (2, 3), (3, 4), (5, 6), (6, 7), (1, 8), (8, 9), (9, 10),
    (1, 11), (11, 12), (12, 13), (1, 0), (0, 14), (14, 16), (0, 15), (15, 17),
)  # fmt: skip
COLOURS = (
    (255, 0, 0), (255, 85, 0), (255, 170, 0), (255, 255, 0), (170, 255, 0), (85, 255, 0),
    (0, 255, 0), (0, 255, 85), (0, 255, 170), (0, 255, 255), (0, 170, 255), (0, 85, 255),
    (0, 0, 255), (85, 0, 255), (170, 0, 255), (255, 0, 255), (255, 0, 170), (255, 0, 85),
)  # fmt: skip
FINGERS = tuple((0 if j % 4 == 0 else j, j + 1) for j in range(20))


def network(path: str, name: str, outputs: int) -> Any:
    """An ONNX file read by OpenCV's DNN, kept by its file; Failed when it isn't a network
    with `outputs` outputs."""
    if path in nets:
        return nets[path]
    cv2 = needs("cv2")
    try:
        net = cv2.dnn.readNetFromONNX(path)
    except cv2.error as e:
        raise Failed(400, f"{name} can't be read: {e}") from e
    if len(net.getUnconnectedOutLayersNames()) != outputs:
        raise Failed(400, f"{name} isn't the ONNX file JIG pins for it")
    nets[path] = net
    return net


def _suppressed(boxes: np.ndarray, scores: np.ndarray) -> list[int]:
    """The boxes kept, highest score first, each dropped that overlaps a kept one too much."""
    order, kept = list(np.argsort(-scores)), []
    areas = (boxes[:, 2] - boxes[:, 0] + 1) * (boxes[:, 3] - boxes[:, 1] + 1)
    while order:
        i, order = order[0], order[1:]
        kept.append(i)
        if not order:
            break
        rest = np.array(order)
        w = np.minimum(boxes[i, 2], boxes[rest, 2]) - np.maximum(boxes[i, 0], boxes[rest, 0]) + 1
        h = np.minimum(boxes[i, 3], boxes[rest, 3]) - np.maximum(boxes[i, 1], boxes[rest, 1]) + 1
        inter = np.maximum(w, 0) * np.maximum(h, 0)
        order = list(rest[inter / (areas[i] + areas[rest] - inter) <= OVERLAP])
    return kept


def people(detector: Any, picture: np.ndarray) -> np.ndarray:
    """The people YOLOX finds in `picture`, each box x0, y0, x1, y1: the picture fitted into its
    square, grey round it, and its answers at each stride's cells made boxes."""
    cv2 = needs("cv2")
    h, w = picture.shape[:2]
    r = min(DETECTOR[1] / h, DETECTOR[0] / w)
    square = np.full((DETECTOR[1], DETECTOR[0], 3), 114, np.uint8)
    fitted = cv2.resize(picture, (int(w * r), int(h * r)), interpolation=cv2.INTER_LINEAR)
    square[: fitted.shape[0], : fitted.shape[1]] = fitted
    detector.setInput(square.transpose(2, 0, 1)[None].astype(np.float32))
    out = detector.forward()[0]
    cells = []
    for s in STRIDES:
        xs, ys = np.meshgrid(np.arange(DETECTOR[0] // s), np.arange(DETECTOR[1] // s))
        cells.append(np.stack((xs.ravel(), ys.ravel(), np.full(xs.size, s)), 1))
    grid = np.concatenate(cells).astype(np.float32)
    centre = (out[:, :2] + grid[:, :2]) * grid[:, 2:]
    size = np.exp(out[:, 2:4]) * grid[:, 2:]
    boxes = np.concatenate((centre - size / 2, centre + size / 2), 1) / r
    scores = out[:, 4] * out[:, 5]  # a person: anything, and that it's a person
    found = scores > PERSON
    boxes, scores = boxes[found], scores[found]
    return boxes[_suppressed(boxes, scores)] if len(boxes) else boxes


def points(model: Any, picture: np.ndarray, box: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """RTMPose's 133 points of the person in `box`, in the picture's pixels, and each one's score:
    the box padded to the model's shape, scaled into it, and each point where its SimCC answers
    are highest."""
    cv2 = needs("cv2")
    centre = (box[:2] + box[2:]) / 2
    bw, bh = (box[2:] - box[:2]) * PADDING
    aspect = POSE[0] / POSE[1]
    bw, bh = (bw, bw / aspect) if bw > bh * aspect else (bh * aspect, bh)
    k = POSE[0] / bw
    warp = np.array([[k, 0, POSE[0] / 2 - k * centre[0]], [0, k, POSE[1] / 2 - k * centre[1]]])
    crop = cv2.warpAffine(picture, warp, POSE, flags=cv2.INTER_LINEAR)
    x = ((crop - MEAN) / STD).transpose(2, 0, 1)[None].astype(np.float32)
    model.setInput(x)
    simcc_x, simcc_y = model.forward(["simcc_x", "simcc_y"])
    found = np.stack((simcc_x[0].argmax(1), simcc_y[0].argmax(1)), 1) / SIMCC_SPLIT
    scores = np.minimum(simcc_x[0].max(1), simcc_y[0].max(1))
    return (found - np.array(POSE) / 2) / k + centre, scores


def _body(xy: np.ndarray, scores: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """OpenPose's 18 body points from COCO-WholeBody's, the neck where both shoulders are."""
    neck = xy[[5, 6]].mean(0)
    shown = float(scores[5] > SHOWN and scores[6] > SHOWN)
    xy, scores = np.insert(xy, 17, neck, 0), np.insert(scores, 17, shown)
    return xy[list(OPENPOSE)], scores[list(OPENPOSE)]


def _flat(xy: np.ndarray, scores: np.ndarray) -> list[float]:
    """Points as OpenPose's JSON has them, x, y and score for each, a hidden one's all 0."""
    out: list[float] = []
    for (x, y), s in zip(xy, scores, strict=True):
        shown = s > SHOWN
        out += [round(float(x), 2), round(float(y), 2), round(float(s), 3)] if shown else [0, 0, 0]
    return out


def drawn(
    found: list[dict[str, Any]], h: int, w: int, show: tuple[bool, bool, bool], k: float
) -> np.ndarray:
    """OpenPose's stick figures of the people `found` on black, as ControlNet draws them, its
    widths times `k`: limbs as ellipses dimmed, then the joints; hands' bones in a rainbow and
    their joints blue; the face's points white."""
    cv2 = needs("cv2")
    canvas = np.zeros((h, w, 3), np.uint8)
    body, hands, face = show
    if body:
        for (a, b), colour in zip(LIMBS, COLOURS, strict=False):
            for p in found:
                (xy, s) = p["body"]
                if s[a] <= SHOWN or s[b] <= SHOWN:
                    continue
                (x0, y0), (x1, y1) = xy[a], xy[b]
                length = math.hypot(x1 - x0, y1 - y0)
                angle = math.degrees(math.atan2(y0 - y1, x0 - x1))
                centre = (int((x0 + x1) / 2), int((y0 + y1) / 2))
                axes = (int(length / 2), max(1, round(4 * k)))
                polygon = cv2.ellipse2Poly(centre, axes, int(angle), 0, 360, 1)
                cv2.fillConvexPoly(canvas, polygon, colour)
        canvas = (canvas * 0.6).astype(np.uint8)
        for i, colour in enumerate(COLOURS):
            for p in found:
                (xy, s) = p["body"]
                if s[i] > SHOWN:
                    cv2.circle(canvas, _at(xy[i]), max(1, round(4 * k)), colour, -1)
    for p in found if hands else ():
        for xy, s in (p["left"], p["right"]):
            for e, (a, b) in enumerate(FINGERS):
                if s[a] > SHOWN and s[b] > SHOWN:
                    hue = colorsys.hsv_to_rgb(e / len(FINGERS), 1.0, 1.0)
                    colour = tuple(round(c * 255) for c in hue)
                    cv2.line(canvas, _at(xy[a]), _at(xy[b]), colour, max(1, round(2 * k)))
            for i in np.flatnonzero(s > SHOWN):
                cv2.circle(canvas, _at(xy[i]), max(1, round(4 * k)), (0, 0, 255), -1)
    for p in found if face else ():
        xy, s = p["face"]
        for i in np.flatnonzero(s > SHOWN):
            cv2.circle(canvas, _at(xy[i]), max(1, round(3 * k)), (255, 255, 255), -1)
    return canvas


def _at(xy: np.ndarray) -> tuple[int, int]:
    return int(xy[0]), int(xy[1])


def estimate_pose(
    detector_path: str,
    model_path: str,
    image_path: str,
    show: tuple[bool, bool, bool],
    resolution: int,
    folder: str,
) -> dict[str, Any]:
    """The people in a picture by DWPose: their stick figures (`show`ing the body, hands and
    face) at its size, its lines as thick as on a picture `resolution` on its shorter side, and
    their points as OpenPose's JSON. With no one found, the whole picture is tried as one
    person, as DWPose does, so a close-up is still seen; one with no point seen is left out."""
    detector = network(detector_path, "DWPose's person detector", 1)
    model = network(model_path, "DWPose's pose model", 2)
    picture = rgb(image_path)
    h, w = picture.shape[:2]
    boxes = people(detector, picture)
    if not len(boxes):
        boxes = np.array([[0, 0, w, h]], np.float32)
    found = []
    for box in boxes:
        xy, s = points(model, picture, box)
        if not (s > SHOWN).any():  # no one there after all
            continue
        found.append(
            {
                "body": _body(xy[:17], s[:17]),
                "face": (xy[FACE], s[FACE]),
                "left": (xy[LEFT], s[LEFT]),
                "right": (xy[RIGHT], s[RIGHT]),
            }
        )
    pose = {
        "people": [
            {
                "pose_keypoints_2d": _flat(*p["body"]),
                "face_keypoints_2d": _flat(*p["face"]),
                "hand_left_keypoints_2d": _flat(*p["left"]),
                "hand_right_keypoints_2d": _flat(*p["right"]),
            }
            for p in found
        ],
        "canvas_width": w,
        "canvas_height": h,
    }
    figure = drawn(found, h, w, show, min(h, w) / resolution)
    return saved(figure, folder) | {"pose": pose}


def step(body: dict[str, Any]) -> dict[str, Any]:
    """Estimate Pose's step, as the engine asks for it."""
    show = (bool(body["body"]), bool(body["hands"]), bool(body["face"]))
    detector, model, image = str(body["detector"]), str(body["model"]), str(body["image"])
    return estimate_pose(detector, model, image, show, int(body["drawn"]), str(body["into"]))
