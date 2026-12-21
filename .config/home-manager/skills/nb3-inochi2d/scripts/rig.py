#!/usr/bin/env python3
"""Generate an inochi-cli batch (edits.json) for a baseline rig from layers.json.

The rig is a starting point that the agent refines with `inochi render grid`:

  meshes      contour automesh on every part (preset by role)
  Head:: Yaw-Pitch   parallax: parts translate by depth (front hair most, back hair opposite)
  Head:: Roll        head parts rotate around the neck point (mesh deform)
  Eye:: Blink        eyelids squash, open-eye parts fade out, closed-eye parts fade in
                     (Eye:: Left:: Blink / Eye:: Right:: Blink when eyes are split L/R)
  Eye:: Gaze         irises translate, clipped by the eye whites
  Mouth:: Open       closed mouth -> open mouth swap with a vertical stretch
  Breath             body stretch, driven by a sine automation
  Hair:: <name>      sway deform around the part's top edge, driven by SimplePhysics

Usage:
  i2d-rig layers.json --out rig.json [--name NAME] [--yaw-px N] ...
  inochi project.inx batch rig.json -o rigged.inx

Coordinates: world = canvas pixel - canvas centre (y down), the space Inochi Creator
uses for a PSD imported at its default position.
"""
import argparse
import json
import os
import sys

import numpy as np
from PIL import Image

HEAD_DEPTH = {
    # how far a part shifts for Head:: Yaw-Pitch, as a multiple of --yaw-px / --pitch-px
    "back_hair": -0.45, "ear_l": -0.25, "ear_r": -0.25, "head_base": 0.3,
    "eye_whites": 1.0, "eye_white_l": 1.0, "eye_white_r": 1.0,
    "irises": 1.05, "iris_l": 1.05, "iris_r": 1.05,
    "eyelashes": 1.0, "eyelash_l": 1.0, "eyelash_r": 1.0,
    "eyes_closed": 1.0, "eye_closed_l": 1.0, "eye_closed_r": 1.0,
    "eyebrows": 1.1, "brow_l": 1.1, "brow_r": 1.1, "nose": 1.2, "cheek": 0.9,
    "mouth_closed": 0.95, "mouth_open": 0.95,
    "front_hair": 1.3, "side_hair_l": 0.6, "side_hair_r": 0.6, "sway": 0.8, "accessory": 0.8,
}
# contour automesh trims the texture to the mesh outline, which cuts small or
# multi-stroke parts (two eyebrows in one layer). Those get a grid mesh instead.
MESH_PRESET = {
    "body": "large", "back_hair": "large", "head_base": "normal", "front_hair": "normal",
    "side_hair_l": "normal", "side_hair_r": "normal", "sway": "normal", "accessory": "normal",
    "neck": "normal", "ear_l": "small", "ear_r": "small",
}
GRID_ROLES = {
    "eye_whites", "eye_white_l", "eye_white_r", "irises", "iris_l", "iris_r", "eyes_closed",
    "eye_closed_l", "eye_closed_r", "eyelashes", "eyelash_l", "eyelash_r", "eyebrows", "brow_l",
    "brow_r", "nose", "cheek", "mouth_closed", "mouth_open",
}
SWAY_ROLES = ("front_hair", "side_hair_l", "side_hair_r", "back_hair", "sway")
GRID = [(x, y) for y in (-1, 0, 1) for x in (-1, 0, 1)]


def fmt(v):
    return f"{v:.4f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)


def at(*vals):
    return ",".join(fmt(float(v)) for v in vals)


def op(command, **options):
    return {"command": command, "options": {k.replace("_", "-"): (fmt(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v) for k, v in options.items()}}


def boxes(manifest_path):
    with open(manifest_path) as f:
        m = json.load(f)
    root = os.path.dirname(os.path.abspath(manifest_path))
    w, h = m["canvas"]
    cx, cy = w / 2, h / 2
    parts = []
    for layer in m["layers"]:
        al = np.asarray(Image.open(os.path.join(root, layer["file"])).convert("RGBA"))[..., 3]
        bb = Image.fromarray((al > 16).astype(np.uint8) * 255).getbbox()
        if not bb:
            print(f"skip empty layer {layer['name']}", file=sys.stderr)
            continue
        x0, y0, x1, y1 = bb
        parts.append({
            "name": layer["name"], "role": layer.get("role", "static"),
            "box": (x0 - cx, y0 - cy, x1 - cx, y1 - cy),
            "center": ((x0 + x1) / 2 - cx, (y0 + y1) / 2 - cy),
            "top": ((x0 + x1) / 2 - cx, y0 - cy),
            "bottom": ((x0 + x1) / 2 - cx, y1 - cy),
            "size": (x1 - x0, y1 - y0),
        })
    return m, (w, h), parts


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("manifest")
    ap.add_argument("--out", default="rig.json")
    ap.add_argument("--name", help="model name for project meta")
    ap.add_argument("--yaw-px", type=float, help="max horizontal parallax in px (default 2%% of canvas width)")
    ap.add_argument("--pitch-px", type=float, help="max vertical parallax in px (default 1.2%% of canvas height)")
    ap.add_argument("--roll", type=float, default=0.12, help="head roll at +-1 in radians")
    ap.add_argument("--gaze-px", type=float, help="iris travel in px (default 35%% of eye-white half width)")
    ap.add_argument("--sway", type=float, default=0.18, help="hair sway angle at +-1 in radians")
    ap.add_argument("--no-physics", action="store_true")
    ap.add_argument("--no-automesh", action="store_true", help="meshes already exist")
    a = ap.parse_args()

    m, (w, h), parts = boxes(a.manifest)
    by_role = {}
    for p in parts:
        by_role.setdefault(p["role"], []).append(p)
    yaw = a.yaw_px or w * 0.02
    pitch = a.pitch_px or h * 0.012
    ops = []
    summary = []

    # ---- meshes
    if not a.no_automesh:
        for p in parts:
            if p["role"] in GRID_ROLES:
                segs = lambda n: max(2, min(8, round(n / 24)))
                ops.append(op("mesh automesh", node=p["name"], mode="grid", x_segments=segs(p["size"][0]),
                              y_segments=segs(p["size"][1]), margin=0.05))
            else:
                ops.append(op("mesh automesh", node=p["name"], mode="contour", preset=MESH_PRESET.get(p["role"], "normal")))

    head_parts = [p for p in parts if p["role"] in HEAD_DEPTH]

    # ---- Head:: Yaw-Pitch (parallax)
    if head_parts:
        name = "Head:: Yaw-Pitch"
        ops.append(op("param add", name=name, vec2=True, min="-1,-1", max="1,1", defaults="0,0"))
        for p in head_parts:
            d = HEAD_DEPTH[p["role"]]
            for prop, amount, axis in (("transform.t.x", yaw, 0), ("transform.t.y", pitch, 1)):
                ops.append(op("binding add", param=name, node=p["name"], property=prop))
                for x, y in GRID:
                    v = (x, y)[axis] * amount * d
                    ops.append(op("key set", param=name, node=p["name"], property=prop, at=at(x, y), value=round(v, 2)))
        summary.append(f"{name}: {len(head_parts)} parts, yaw {yaw:.0f}px, pitch {pitch:.0f}px")

    # ---- Head:: Roll (rotate head parts around the neck)
    head_base = (by_role.get("head_base") or [None])[0]
    if head_base:
        neck = head_base["bottom"]
        name = "Head:: Roll"
        ops.append(op("param add", name=name, min="-1", max="1", defaults="0"))
        roll_parts = [p for p in head_parts]
        for p in roll_parts:
            ops.append(op("key reset", param=name, node=p["name"], property="deform", at="0"))
            for v in (-1, 1):
                ops.append(op("mesh transform", node=p["name"], param=name, at=at(v), angle=round(a.roll * v, 4),
                              center=at(*neck), space="world"))
        summary.append(f"{name}: {len(roll_parts)} parts around neck {at(*neck)}")

    # ---- eyes
    def eye_set(side):
        sfx = {"": ("eye_whites", "irises", "eyelashes", "eyes_closed"),
               "l": ("eye_white_l", "iris_l", "eyelash_l", "eye_closed_l"),
               "r": ("eye_white_r", "iris_r", "eyelash_r", "eye_closed_r")}[side]
        return [by_role.get(r, []) for r in sfx]

    sides = [s for s in ("l", "r") if any(eye_set(s)[:2])] or ([""] if any(eye_set("")[:2]) else [])
    for side in sides:
        whites, irises, lashes, closed = eye_set(side)
        opened = whites + irises + lashes
        if not opened:
            continue
        name = {"": "Eye:: Blink", "l": "Eye:: Left:: Blink", "r": "Eye:: Right:: Blink"}[side]
        ops.append(op("param add", name=name, min="0", max="1", defaults="0"))
        ops.append(op("param axis-add", param=name, axis="0", value="0.6"))
        ref = (whites or opened)[0]
        lid_center = at(ref["center"][0], ref["box"][1] + ref["size"][1] * 0.65)
        for p in opened:
            ops.append(op("key reset", param=name, node=p["name"], property="deform", at="0"))
            ops.append(op("mesh transform", node=p["name"], param=name, at="0.6", scale="1,0.45", center=lid_center, space="world"))
            ops.append(op("mesh transform", node=p["name"], param=name, at="1", scale="1,0.2", center=lid_center, space="world"))
            ops.append(op("binding add", param=name, node=p["name"], property="opacity"))
            for v, o in ((0, 1), (0.6, 1), (1, 0)):
                ops.append(op("key set", param=name, node=p["name"], property="opacity", at=at(v), value=o))
        for p in closed:
            ops.append(op("binding add", param=name, node=p["name"], property="opacity"))
            for v, o in ((0, 0), (0.6, 0), (1, 1)):
                ops.append(op("key set", param=name, node=p["name"], property="opacity", at=at(v), value=o))
        summary.append(f"{name}: {len(opened)} open parts, {len(closed)} closed parts")

    # gaze: one 2D parameter for both irises, clipped by the eye whites
    all_irises = by_role.get("irises", []) + by_role.get("iris_l", []) + by_role.get("iris_r", [])
    all_whites = by_role.get("eye_whites", []) + by_role.get("eye_white_l", []) + by_role.get("eye_white_r", [])
    if all_irises:
        name = "Eye:: Gaze"
        ref = (all_whites or all_irises)[0]
        half = ref["size"][0] / (4 if ref["role"] == "eye_whites" else 2)
        gx = a.gaze_px or max(2.0, half * 0.35)
        gy = gx * 0.5
        ops.append(op("param add", name=name, vec2=True, min="-1,-1", max="1,1", defaults="0,0"))
        for p in all_irises:
            for prop, amount, axis in (("transform.t.x", gx, 0), ("transform.t.y", gy, 1)):
                ops.append(op("binding add", param=name, node=p["name"], property=prop))
                for x, y in GRID:
                    ops.append(op("key set", param=name, node=p["name"], property=prop, at=at(x, y), value=round((x, y)[axis] * amount, 2)))
            side = p["role"][-2:] if p["role"].endswith(("_l", "_r")) else ""
            for wpart in all_whites:
                wside = wpart["role"][-2:] if wpart["role"].endswith(("_l", "_r")) else ""
                if side == wside or not side or not wside:
                    ops.append(op("mask add", node=p["name"], source=wpart["name"], mode="Mask"))
        summary.append(f"{name}: irises +-{gx:.0f}px / +-{gy:.0f}px, masked by eye whites")

    # ---- mouth
    closed_m = by_role.get("mouth_closed", [])
    open_m = by_role.get("mouth_open", [])
    if closed_m or open_m:
        name = "Mouth:: Open"
        ops.append(op("param add", name=name, min="0", max="1", defaults="0"))
        if open_m:
            ops.append(op("param axis-add", param=name, axis="0", value="0.3"))
            for p in closed_m:
                ops.append(op("binding add", param=name, node=p["name"], property="opacity"))
                for v, o in ((0, 1), (0.3, 0), (1, 0)):
                    ops.append(op("key set", param=name, node=p["name"], property="opacity", at=at(v), value=o))
            for p in open_m:
                ops.append(op("binding add", param=name, node=p["name"], property="opacity"))
                for v, o in ((0, 0), (0.3, 1), (1, 1)):
                    ops.append(op("key set", param=name, node=p["name"], property="opacity", at=at(v), value=o))
                c = at(p["center"][0], p["box"][1])
                for v in (0, 0.3):
                    ops.append(op("mesh transform", node=p["name"], param=name, at=at(v), scale="1,0.35", center=c, space="world"))
                ops.append(op("key reset", param=name, node=p["name"], property="deform", at="1"))
        else:
            for p in closed_m:
                ops.append(op("key reset", param=name, node=p["name"], property="deform", at="0"))
                ops.append(op("mesh transform", node=p["name"], param=name, at="1", scale="0.9,3.5", center=at(*p["center"]), space="world"))
        summary.append(f"{name}: {'swap closed/open' if open_m else 'stretch closed mouth'}")

    # ---- breath
    body = (by_role.get("body") or [None])[0]
    if body:
        name = "Breath"
        ops.append(op("param add", name=name, min="0", max="1", defaults="0"))
        ops.append(op("key reset", param=name, node=body["name"], property="deform", at="0"))
        ops.append(op("mesh transform", node=body["name"], param=name, at="1", scale="1.01,1.025", center=at(*body["bottom"]), space="world"))
        ops.append(op("automation add", name="Breathing", type="sine"))
        ops.append(op("automation bind", name="Breathing", param=name, axis="0", range="0,1"))
        ops.append(op("automation set", name="Breathing", speed="0.25"))
        summary.append(f"{name}: body stretch + sine automation")

    # ---- hair / accessory sway with physics
    anchor = head_base["name"] if head_base else None
    for p in parts:
        if p["role"] not in SWAY_ROLES:
            continue
        label = p["name"].replace("_", " ").title()
        name = f"Hair:: {label}" if "hair" in p["role"] else f"Sway:: {label}"
        ops.append(op("param add", name=name, vec2=True, min="-1,-1", max="1,1", defaults="0,0"))
        amount = a.sway * (0.6 if p["role"] == "back_hair" else 1.0)
        for x, y in GRID:
            if x == 0:
                ops.append(op("key reset", param=name, node=p["name"], property="deform", at=at(x, y)))
            else:
                ops.append(op("mesh transform", node=p["name"], param=name, at=at(x, y), angle=round(-amount * x, 4),
                              center=at(*p["top"]), space="world"))
        if not a.no_physics:
            phys = f"Physics:: {label}"
            length = max(20.0, p["size"][1] * 0.5)
            ops.append(op("node add", type="SimplePhysics", name=phys, parent=anchor or p["name"]))
            ops.append(op("physics map", node=phys, param=name))
            ops.append(op("physics set", node=phys, model="Pendulum", mapping="AngleLength", length=round(length, 1),
                          frequency=1.4 if p["role"] == "front_hair" else 1.0, angle_damping=0.6, length_damping=0.6,
                          output_scale="1,1"))
        summary.append(f"{name}: sway +-{amount:.2f} rad around top edge" + ("" if a.no_physics else " + SimplePhysics"))

    if a.name:
        ops.append(op("project meta", name=a.name))
    ops.append(op("project check"))

    # `key reset` needs the deform binding, which the first `mesh transform` creates:
    # move each reset right after the last transform of the same (param, node)
    resets = [o for o in ops if o["command"] == "key reset"]
    ops = [o for o in ops if o["command"] != "key reset"]
    for r in resets:
        k = (r["options"]["param"], r["options"]["node"])
        idx = max((i for i, o in enumerate(ops) if o["command"] == "mesh transform"
                   and (o["options"].get("param"), o["options"].get("node")) == k), default=None)
        if idx is not None:
            ops.insert(idx + 1, r)

    with open(a.out, "w") as f:
        json.dump(ops, f, indent=1, ensure_ascii=False)
    print(f"wrote {a.out}: {len(ops)} operations")
    for s in summary:
        print("  " + s)
    unknown = [p["name"] for p in parts if p["role"] == "static"]
    if unknown:
        print("  static (no rig): " + ", ".join(unknown))


if __name__ == "__main__":
    main()
