#!/usr/bin/env python3
"""Nano Banana 3 client via NanoGPT's Image API (POST /api/v1/images).

Standard library only. Reads the API key from NANOGPT_API_KEY.

Subcommands:
  generate    text (+ optional reference images) -> one image
  extract     master image -> one full-canvas transparent part layer
  edit        master image + instruction -> edited full image (e.g. eyes closed)
  decompose   master image -> background plate + foreground layers (NB3 layer-decomposition mode)
  recover     fetch the result of a decompose call whose connection dropped
  models      show what NanoGPT currently supports for the model (no key needed)

Every call writes <output>.json next to the first image with the prompt, model,
cost and remaining balance. --dry-run prints the request body (image data
elided) and makes no network call.

NanoGPT does not offer mask (inpainting) editing for Nano Banana 3; use
`i2d-layers crop` + `edit` + `i2d-layers diff` instead.
"""
import argparse
import base64
import json
import mimetypes
import os
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = os.environ.get("NANOGPT_BASE_URL", "https://api.nano-gpt.com").rstrip("/")
MODEL = os.environ.get("NB3_MODEL", "nano-banana-3")
TIMEOUT = int(os.environ.get("NB3_TIMEOUT", "600"))

KEEP_CANVAS = (
    "Keep the exact canvas size, framing and pixel coordinates of the input image. "
    "Do not re-center, zoom, crop, rotate or redraw the character in a different pose. "
    "Keep the art style, line weight and colors identical to the input."
)


def data_url(path):
    mime = mimetypes.guess_type(path)[0] or "image/png"
    with open(path, "rb") as f:
        return f"data:{mime};base64," + base64.b64encode(f.read()).decode("ascii")


def redact(body):
    def walk(v):
        if isinstance(v, dict):
            return {k: walk(x) for k, x in v.items()}
        if isinstance(v, list):
            return [walk(x) for x in v]
        if isinstance(v, str) and v.startswith("data:") and len(v) > 200:
            return v[:v.index(",") + 1] + f"<{len(v)} chars>"
        if isinstance(v, str) and len(v) > 2000:
            return f"<{len(v)} chars>"
        return v
    return walk(body)


def api_key():
    key = os.environ.get("NANOGPT_API_KEY")
    if not key:
        sys.exit("NANOGPT_API_KEY is not set")
    return key


def request(method, url, body=None, headers=None, retries=3):
    hdrs = {"x-api-key": api_key(), "Accept": "application/json"}
    if body is not None:
        hdrs["Content-Type"] = "application/json"
    hdrs.update(headers or {})
    data = json.dumps(body).encode("utf-8") if body is not None else None
    for attempt in range(retries):
        req = urllib.request.Request(url, data=data, method=method, headers=hdrs)
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")
            # NanoGPT: retry 408/429/500/503 (respecting Retry-After); never retry 400/401/402/403/404/409/413
            if e.code in (408, 429, 500, 502, 503, 504) and attempt + 1 < retries:
                wait = e.headers.get("Retry-After")
                time.sleep(float(wait) if wait and wait.isdigit() else 10 * (attempt + 1))
                continue
            hint = {401: " (check NANOGPT_API_KEY)", 402: " (insufficient NanoGPT balance)"}.get(e.code, "")
            sys.exit(f"HTTP {e.code}{hint}: {detail[:2000]}")
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt + 1 < retries:
                time.sleep(10 * (attempt + 1))
                continue
            sys.exit(f"request failed: {e}")


def download(url):
    with urllib.request.urlopen(url, timeout=TIMEOUT) as r:
        return r.read()


def collect(resp):
    """Return image bytes in output order from data[i].b64_json or data[i].url."""
    images = []
    for item in resp.get("data", []) or []:
        if not isinstance(item, dict):
            continue
        if item.get("b64_json"):
            images.append(base64.b64decode(item["b64_json"]))
        elif item.get("url"):
            u = item["url"]
            images.append(base64.b64decode(u.split(",", 1)[1]) if u.startswith("data:") else download(u))
    return images


def ext_for(data):
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if data[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    if data.lstrip()[:1] == b"<":
        return ".svg"
    return ".bin"


def save_results(args, body, resp, outputs, t0):
    images = collect(resp)
    if not images:
        print(json.dumps(redact(resp), indent=2, ensure_ascii=False)[:4000], file=sys.stderr)
        sys.exit("no image in response (blocked, or the prompt was rejected)")
    written = []
    for i, data in enumerate(images):
        path = outputs(i, data) if callable(outputs) else (outputs[i] if i < len(outputs) else None)
        if path is None:
            path = os.path.splitext(outputs[0])[0] + f"_{i}{ext_for(data)}"
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)
        written.append(path)
    meta = {
        "model": body.get("model"),
        "seconds": round(time.time() - t0, 1),
        "cost": resp.get("cost"),
        "remainingBalance": resp.get("remainingBalance"),
        "request": redact(body),
        "outputs": written,
    }
    with open(os.path.splitext(written[0])[0] + ".json", "w") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)
    for p in written:
        print(p)
    if resp.get("cost") is not None:
        print(f"[cost] ${resp['cost']}  remaining ${resp.get('remainingBalance')}", file=sys.stderr)
    return written


def run(args, body, outputs, headers=None):
    if args.dry_run:
        print(json.dumps(redact(body), indent=2, ensure_ascii=False))
        return
    t0 = time.time()
    resp = request("POST", f"{BASE}/api/v1/images", body, headers)
    return save_results(args, body, resp, outputs, t0)


def base_body(args, prompt, images, background=None):
    body = {
        "model": MODEL,
        "prompt": prompt,
        "n": 1,
        "resolution": args.size.lower(),
        "output_format": "png",
    }
    if images:
        body["input_references"] = [data_url(p) for p in images]
    if args.aspect:
        body["aspect_ratio"] = args.aspect
    bg = background or args.background
    if bg and bg != "auto":
        body["background"] = bg
    if args.thinking:
        body["thinking_level"] = args.thinking
    if getattr(args, "seed", None) is not None:
        body["seed"] = args.seed
    return body


def cmd_generate(args):
    run(args, base_body(args, args.prompt, args.ref or []), [args.out])


def cmd_extract(args):
    others = f" Remove everything that is not the {args.part}, including {args.exclude}." if args.exclude else (
        f" Remove everything that is not the {args.part}.")
    hidden = f" {args.complete}" if args.complete else (
        " Where other parts covered it, complete the hidden area naturally so the part is whole.")
    prompt = (
        f"Extract only the {args.part} of this character as a single layer on a fully transparent background."
        f"{others}{hidden} {KEEP_CANVAS} Output one image."
    )
    if args.extra:
        prompt += " " + args.extra
    run(args, base_body(args, prompt, [args.image] + (args.ref or []), background="transparent"), [args.out])


def cmd_edit(args):
    prompt = f"{args.prompt} Change nothing else. {KEEP_CANVAS}"
    run(args, base_body(args, prompt, [args.image] + (args.ref or [])), [args.out])


def slug(name):
    return "".join(c if c.isalnum() else "_" for c in name.lower()).strip("_")


def decompose_outputs(out_dir, names):
    stems = ["00_background"] + [f"{i + 1:02d}_{slug(n)}" for i, n in enumerate(names)]

    def out(i, data):
        stem = stems[i] if i < len(stems) else f"{i:02d}_extra"
        return os.path.join(out_dir, stem + ext_for(data))
    return out


def cmd_decompose(args):
    names = [n.strip() for n in args.layers.split(",") if n.strip()]
    total = len(names) + 1
    if not 3 <= total <= 6:
        sys.exit("decompose returns 3..6 layers in total including the background: give 2..5 foreground names (back to front)")
    listing = "; ".join(f"layer {i + 1}: {n}" for i, n in enumerate(names))
    prompt = (
        f"Decompose this image into {total} full-canvas layers. "
        f"Layer 0: the fully inpainted background with every foreground element removed. "
        f"Then, back to front, each on a transparent background: {listing}. "
        "Each layer must be complete where it was hidden behind layers in front of it. "
        f"{KEEP_CANVAS}"
    )
    if args.extra:
        prompt += " " + args.extra
    request_id = args.request_id or f"nb3-{secrets.token_hex(12)}"
    body = {
        "model": MODEL,
        "prompt": prompt,
        "nano_banana_3_mode": "layer-decomposition",
        "num_layers": total,
        "resolution": args.size.lower(),
        "input_references": [data_url(args.image)],
        "clientRequestId": request_id,
    }
    os.makedirs(args.out_dir, exist_ok=True)
    with open(os.path.join(args.out_dir, "request_id.txt"), "w") as f:
        f.write(request_id + "\n" + json.dumps(names) + "\n")
    if not args.dry_run:
        print(f"[clientRequestId] {request_id}  (if the connection drops: nb3 recover --id {request_id} --out-dir {args.out_dir})",
              file=sys.stderr)
    written = run(args, body, decompose_outputs(args.out_dir, names), headers={"Idempotency-Key": request_id})
    if written and len(written) != total:
        print(f"warning: asked for {total} layers, got {len(written)}; check the file names against the images", file=sys.stderr)


def cmd_recover(args):
    names = []
    rid_file = os.path.join(args.out_dir, "request_id.txt")
    if os.path.exists(rid_file):
        lines = open(rid_file).read().splitlines()
        if len(lines) > 1:
            names = json.loads(lines[1])
    t0 = time.time()
    resp = request("GET", f"{BASE}/api/generate-image/recovery?clientRequestId={urllib.parse.quote(args.id)}")
    save_results(args, {"model": MODEL, "clientRequestId": args.id}, resp, decompose_outputs(args.out_dir, names), t0)


def cmd_models(args):
    req = urllib.request.Request(f"{BASE}/api/v1/images/models", headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r).get("data", [])
    for m in data:
        if m.get("id") == args.model:
            print(json.dumps({k: m.get(k) for k in ("id", "name", "capabilities", "pricing", "supported_parameters")},
                             indent=1, ensure_ascii=False))
            return
    sys.exit(f"{args.model} not found; nano-banana models: " + ", ".join(m["id"] for m in data if "banana" in m.get("id", "")))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p, thinking="high"):
        p.add_argument("--aspect", default=None, help="e.g. 3:4 (match the master image)")
        p.add_argument("--size", default="2k", type=str.lower, choices=["1k", "2k", "4k"])
        p.add_argument("--background", default="auto", choices=["auto", "transparent", "opaque"])
        p.add_argument("--thinking", default=thinking, choices=["minimal", "high"])
        p.add_argument("--seed", type=int)
        p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("generate")
    p.add_argument("--prompt", required=True)
    p.add_argument("--ref", action="append", help="reference image (repeatable, up to 14)")
    p.add_argument("--out", required=True)
    common(p, "minimal")
    p.set_defaults(fn=cmd_generate)

    p = sub.add_parser("extract")
    p.add_argument("--image", required=True, help="master image (or head crop)")
    p.add_argument("--part", required=True, help='e.g. "front hair (bangs)"')
    p.add_argument("--exclude", help='what to drop, e.g. "the face, eyes and the hair ribbon"')
    p.add_argument("--complete", help="custom instruction for hidden areas")
    p.add_argument("--extra", help="extra prompt text")
    p.add_argument("--ref", action="append")
    p.add_argument("--out", required=True)
    common(p)
    p.set_defaults(fn=cmd_extract)

    p = sub.add_parser("edit")
    p.add_argument("--image", required=True)
    p.add_argument("--prompt", required=True, help='e.g. "Close both eyes gently."')
    p.add_argument("--ref", action="append")
    p.add_argument("--out", required=True)
    common(p)
    p.set_defaults(fn=cmd_edit)

    p = sub.add_parser("decompose")
    p.add_argument("--image", required=True)
    p.add_argument("--layers", required=True, help="comma separated foreground names, back to front (2..5)")
    p.add_argument("--extra")
    p.add_argument("--out-dir", required=True)
    p.add_argument("--request-id", help="clientRequestId (16-80 of [A-Za-z0-9_-]); generated if omitted")
    p.add_argument("--size", default="2k", type=str.lower, choices=["1k", "2k", "4k"])
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(fn=cmd_decompose)

    p = sub.add_parser("recover")
    p.add_argument("--id", required=True, help="clientRequestId printed by decompose")
    p.add_argument("--out-dir", required=True)
    p.set_defaults(fn=cmd_recover, dry_run=False)

    p = sub.add_parser("models")
    p.add_argument("--model", default=MODEL)
    p.set_defaults(fn=cmd_models)

    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
