#!/usr/bin/env python3
"""Layer post-processing for NB3 -> Inochi2D.

Subcommands:
  init      directory of NN_<name>.png -> layers.json manifest (back to front)
  fit       resize an NB3 output to the master canvas size (RGBA)
  fix-alpha key out an opaque flat background that NB3 sometimes returns
  clean     zero out faint alpha (< threshold) and optional colour fringe
  crop      crop a box from the master and upscale it (for face parts)
  uncrop    put a layer made on a crop back into master coordinates
  diff      extract only what changed between a crop and its edited version
  compose   recomposite the manifest, diff against the master, report problems
  bbox      print bounding boxes in Inochi2D world coordinates
  psd       write the manifest as a layered PSD for `inochi ... project import`

Manifest (layers.json), paths relative to the manifest file:
  {"canvas": [W, H], "base": "base.png",
   "layers": [{"name": "back_hair", "file": "layers/01_back_hair.png", "role": "back_hair", "group": "Hair"}]}
Layers are listed back to front. Inochi2D world coordinates are canvas pixels
minus the canvas centre (x right, y down).
"""
import argparse
import json
import os
import re
import sys

import numpy as np
from PIL import Image

ROLES = {
    "back_hair", "body", "neck", "head_base", "ear_l", "ear_r",
    "eye_whites", "eye_white_l", "eye_white_r", "irises", "iris_l", "iris_r",
    "eyelashes", "eyelash_l", "eyelash_r", "eyes_closed", "eye_closed_l", "eye_closed_r",
    "eyebrows", "brow_l", "brow_r", "nose", "cheek", "mouth_closed", "mouth_open",
    "front_hair", "side_hair_l", "side_hair_r", "sway", "accessory", "static",
}


def load(path):
    return Image.open(path).convert("RGBA")


def rgba(path):
    return np.asarray(load(path)).astype(np.int32)


def save(arr, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA").save(path)


def read_manifest(path):
    with open(path) as f:
        m = json.load(f)
    root = os.path.dirname(os.path.abspath(path))
    m["_root"] = root
    for layer in m["layers"]:
        layer["_path"] = os.path.join(root, layer["file"])
    if m.get("base"):
        m["_base"] = os.path.join(root, m["base"])
    return m


def guess_role(name):
    n = name.lower()
    if n in ROLES:
        return n
    for r in sorted(ROLES, key=len, reverse=True):
        if n.startswith(r):
            return r
    if "hat" in n or "ribbon" in n or "braid" in n or "tail" in n or "ahoge" in n:
        return "sway"
    return "static"


# ---------------------------------------------------------------- commands

def cmd_init(a):
    files = sorted(f for f in os.listdir(a.dir) if f.lower().endswith(".png"))
    root = os.path.dirname(os.path.abspath(a.out))
    layers = []
    canvas = None
    for f in files:
        stem = os.path.splitext(f)[0]
        name = re.sub(r"^\d+[_-]", "", stem)
        if name in ("background",) and not a.keep_background:
            continue
        p = os.path.join(a.dir, f)
        size = Image.open(p).size
        canvas = canvas or list(size)
        if list(size) != canvas:
            print(f"warning: {f} is {size}, canvas is {canvas}; run `fit` first", file=sys.stderr)
        layers.append({"name": name, "file": os.path.relpath(p, root), "role": guess_role(name)})
    m = {"canvas": canvas, "layers": layers}
    if a.base:
        m["base"] = os.path.relpath(a.base, root)
    with open(a.out, "w") as f:
        json.dump(m, f, indent=2, ensure_ascii=False)
    for l in layers:
        print(f"{l['role']:>14}  {l['name']}")
    print(f"wrote {a.out}  (check the roles; they drive i2d-rig)")


def cmd_fit(a):
    base = Image.open(a.base)
    im = load(a.src)
    if im.size != base.size:
        ra, rb = im.size[0] / im.size[1], base.size[0] / base.size[1]
        if abs(ra - rb) > 0.01:
            print(f"warning: aspect differs ({im.size} vs {base.size}); registration may be off", file=sys.stderr)
        im = im.resize(base.size, Image.LANCZOS)
    im.save(a.out or a.src)
    print(a.out or a.src)


def cmd_fix_alpha(a):
    arr = rgba(a.src)
    alpha = arr[..., 3]
    if (alpha < 250).mean() > 0.05 and not a.force:
        print("already transparent; nothing to do (use --force to key anyway)")
        if a.out and a.out != a.src:
            save(arr, a.out)
        return
    h, w = alpha.shape
    border = np.concatenate([arr[0, :, :3], arr[-1, :, :3], arr[:, 0, :3], arr[:, -1, :3]])
    key = np.median(border, axis=0)
    dist = np.abs(arr[..., :3] - key).max(axis=2)
    similar = dist <= a.tolerance
    # background = connected regions of key-coloured pixels that touch the border
    from scipy import ndimage
    labels, _ = ndimage.label(similar)
    edge_labels = np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))
    bg = np.isin(labels, edge_labels[edge_labels > 0])
    out = arr.copy()
    out[..., 3] = np.where(bg, 0, alpha)
    # soften the edge: pixels next to the key colour get partial alpha
    edge = (~bg) & (dist <= a.tolerance * 2)
    out[..., 3] = np.where(edge, np.minimum(out[..., 3], (dist * 255 // max(1, a.tolerance * 2))), out[..., 3])
    save(out, a.out or a.src)
    print(f"keyed {bg.mean():.1%} of pixels (key colour {key.astype(int).tolist()})")


def cmd_clean(a):
    arr = rgba(a.src)
    arr[..., 3] = np.where(arr[..., 3] < a.threshold, 0, arr[..., 3])
    arr[arr[..., 3] == 0, :3] = 0
    save(arr, a.out or a.src)
    print(a.out or a.src)


def parse_box(s):
    x0, y0, x1, y1 = (int(round(float(v))) for v in s.split(","))
    return x0, y0, x1, y1


def cmd_crop(a):
    im = load(a.src)
    box = parse_box(a.box)
    c = im.crop(box)
    if a.scale != 1:
        c = c.resize((round(c.width * a.scale), round(c.height * a.scale)), Image.LANCZOS)
    c.save(a.out)
    print(f"{a.out} {c.size}")


def cmd_uncrop(a):
    base = Image.open(a.base)
    x0, y0, x1, y1 = parse_box(a.box)
    part = load(a.src).resize((x1 - x0, y1 - y0), Image.LANCZOS)
    canvas = Image.new("RGBA", base.size, (0, 0, 0, 0))
    canvas.paste(part, (x0, y0))
    canvas.save(a.out)
    print(a.out)


def cmd_diff(a):
    before = rgba(a.before)
    after = rgba(a.after)
    if before.shape != after.shape:
        after = np.asarray(Image.fromarray(after.astype(np.uint8)).resize(before.shape[1::-1], Image.LANCZOS)).astype(np.int32)
    d = np.abs(after[..., :3] - before[..., :3]).max(axis=2)
    mask = d > a.threshold
    if a.grow:
        from PIL import ImageFilter
        m = Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(a.grow * 2 + 1))
        m = m.filter(ImageFilter.GaussianBlur(a.feather)) if a.feather else m
        mask_a = np.asarray(m).astype(np.int32)
    else:
        mask_a = mask * 255
    out = after.copy()
    out[..., 3] = np.minimum(after[..., 3], mask_a)
    save(out, a.out)
    print(f"changed area {mask.mean():.1%}")


def composite(m):
    w, h = m["canvas"]
    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    skip = set(a for a in m.get("_skip", []))
    for layer in m["layers"]:
        if layer["name"] in skip:
            continue
        im = load(layer["_path"])
        if im.size != (w, h):
            raise SystemExit(f"{layer['file']} is {im.size}, canvas is {(w, h)}; run `fit` first")
        canvas.alpha_composite(im)
    return canvas


def cmd_compose(a):
    m = read_manifest(a.manifest)
    # alternate states are hidden by default, as in the rest pose
    alt = {"eyes_closed", "eye_closed_l", "eye_closed_r", "mouth_open"}
    m["_skip"] = [l["name"] for l in m["layers"] if l.get("role") in alt and not a.all]
    comp = composite(m)
    comp.save(a.out)
    report = {"composite": a.out, "layers": []}
    for layer in m["layers"]:
        al = np.asarray(load(layer["_path"]))[..., 3]
        bb = Image.fromarray(al).getbbox()
        report["layers"].append({"name": layer["name"], "coverage": round(float((al > 16).mean()), 4), "bbox": bb})
        if bb is None:
            print(f"EMPTY  {layer['name']}: layer has no visible pixels")
        elif (al > 16).mean() > 0.9:
            print(f"OPAQUE {layer['name']}: covers >90% of the canvas; run fix-alpha")
    if m.get("_base"):
        base = Image.open(m["_base"]).convert("RGBA")
        if base.size != comp.size:
            base = base.resize(comp.size, Image.LANCZOS)
        b = np.asarray(base).astype(np.int32)
        c = np.asarray(comp).astype(np.int32)
        fg = b[..., 3] > 16 if (b[..., 3] < 250).any() else None
        # flat background of the master: estimate from the border
        if fg is None:
            border = np.concatenate([b[0, :, :3], b[-1, :, :3], b[:, 0, :3], b[:, -1, :3]])
            key = np.median(border, axis=0)
            fg = np.abs(b[..., :3] - key).max(axis=2) > 24
        holes = fg & (c[..., 3] < 128)
        over = (~fg) & (c[..., 3] >= 128)
        flat = c.copy()
        flat_rgb = (c[..., :3] * c[..., 3:4] + b[..., :3] * (255 - c[..., 3:4])) // 255
        err = np.abs(flat_rgb - b[..., :3]).max(axis=2)
        err_fg = err[fg]
        report.update({
            "holes_ratio": round(float(holes.sum() / max(1, fg.sum())), 4),
            "overflow_ratio": round(float(over.sum() / max(1, fg.sum())), 4),
            "mean_abs_error": round(float(err_fg.mean()), 2) if err_fg.size else None,
            "p95_abs_error": round(float(np.percentile(err_fg, 95)), 2) if err_fg.size else None,
        })
        if a.diff:
            vis = np.zeros_like(b)
            vis[..., 0] = np.clip(err * 3, 0, 255)
            vis[..., 1] = np.where(holes, 255, 0)
            vis[..., 2] = np.where(over, 255, 0)
            vis[..., 3] = 255
            save(vis, a.diff)
            report["diff"] = a.diff
        print(f"holes {report['holes_ratio']:.2%}  overflow {report['overflow_ratio']:.2%}  "
              f"mean err {report['mean_abs_error']}  p95 err {report['p95_abs_error']}")
        print("diff image: red = colour error, green = hole (master has pixels, layers do not), blue = overflow")
    if a.json:
        with open(a.json, "w") as f:
            json.dump(report, f, indent=2)


def cmd_bbox(a):
    m = read_manifest(a.manifest)
    w, h = m["canvas"]
    cx, cy = w / 2, h / 2
    out = {}
    for layer in m["layers"]:
        al = np.asarray(load(layer["_path"]))[..., 3]
        bb = Image.fromarray((al > 16).astype(np.uint8) * 255).getbbox()
        if not bb:
            continue
        x0, y0, x1, y1 = bb
        out[layer["name"]] = {
            "role": layer.get("role", "static"),
            "canvas_bbox": [x0, y0, x1, y1],
            "world_bbox": [x0 - cx, y0 - cy, x1 - cx, y1 - cy],
            "world_center": [(x0 + x1) / 2 - cx, (y0 + y1) / 2 - cy],
            "world_top_center": [(x0 + x1) / 2 - cx, y0 - cy],
        }
    print(json.dumps({"canvas": [w, h], "parts": out}, indent=1))


def cmd_psd(a):
    from psd_tools import PSDImage
    from psd_tools.api.layers import PixelLayer, Group

    m = read_manifest(a.manifest)
    w, h = m["canvas"]
    psd = PSDImage.new("RGBA", (w, h))
    groups = {}
    for layer in m["layers"]:
        im = load(layer["_path"])
        bb = im.getchannel("A").point(lambda v: 255 if v > 0 else 0).getbbox()
        if not bb:
            print(f"skip empty layer {layer['name']}", file=sys.stderr)
            continue
        g = layer.get("group") if a.groups else None
        parent = psd
        if g:
            if g not in groups:
                groups[g] = Group.new(psd, name=g)
            parent = groups[g]
        # frompil adds the layer to `parent` on top of the existing ones (back to front)
        PixelLayer.frompil(im.crop(bb), parent, layer["name"], bb[1], bb[0])
    psd.save(a.out)
    print(f"{a.out}: {len(m['layers'])} layers, {w}x{h}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = ap.add_subparsers(dest="cmd", required=True)

    p = s.add_parser("init"); p.add_argument("dir"); p.add_argument("--base"); p.add_argument("--out", default="layers.json")
    p.add_argument("--keep-background", action="store_true"); p.set_defaults(fn=cmd_init)
    p = s.add_parser("fit"); p.add_argument("src"); p.add_argument("--base", required=True); p.add_argument("--out"); p.set_defaults(fn=cmd_fit)
    p = s.add_parser("fix-alpha"); p.add_argument("src"); p.add_argument("--out"); p.add_argument("--tolerance", type=int, default=28)
    p.add_argument("--force", action="store_true"); p.set_defaults(fn=cmd_fix_alpha)
    p = s.add_parser("clean"); p.add_argument("src"); p.add_argument("--out"); p.add_argument("--threshold", type=int, default=16); p.set_defaults(fn=cmd_clean)
    p = s.add_parser("crop"); p.add_argument("src"); p.add_argument("--box", required=True, help="x0,y0,x1,y1 in master pixels")
    p.add_argument("--scale", type=float, default=2.0); p.add_argument("--out", required=True); p.set_defaults(fn=cmd_crop)
    p = s.add_parser("uncrop"); p.add_argument("src"); p.add_argument("--base", required=True); p.add_argument("--box", required=True)
    p.add_argument("--out", required=True); p.set_defaults(fn=cmd_uncrop)
    p = s.add_parser("diff"); p.add_argument("before"); p.add_argument("after"); p.add_argument("--out", required=True)
    p.add_argument("--threshold", type=int, default=24); p.add_argument("--grow", type=int, default=3); p.add_argument("--feather", type=float, default=1.5)
    p.set_defaults(fn=cmd_diff)
    p = s.add_parser("compose"); p.add_argument("manifest"); p.add_argument("--out", default="composite.png"); p.add_argument("--diff", default="diff.png")
    p.add_argument("--json"); p.add_argument("--all", action="store_true", help="include closed-eye / open-mouth layers"); p.set_defaults(fn=cmd_compose)
    p = s.add_parser("bbox"); p.add_argument("manifest"); p.set_defaults(fn=cmd_bbox)
    p = s.add_parser("psd"); p.add_argument("manifest"); p.add_argument("--out", default="model.psd")
    p.add_argument("--groups", action="store_true", help="put layers in PSD groups by their 'group' field"); p.set_defaults(fn=cmd_psd)

    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
