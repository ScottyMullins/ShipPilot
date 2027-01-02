"""Rebuild only authorized pixels, in a deterministic order, from verified business originals."""

import hashlib
import io
import time

import av
from PIL import Image, ImageDraw, ImageOps

from core.common import Problem, require
from pilot import business_media as media
from pilot.business_orders import fields, valid

MIB = 1024 * 1024


def rectangle(value, minimum=1):
    valid(type(value) is list and len(value) == 4 and all(type(i) is int for i in value))
    x, y, w, h = value
    valid(0 <= x and 0 <= y and w >= minimum and h >= minimum and x + w <= 100 and y + h <= 100)
    return x, y, w, h


def bounds(r, size, *, cover):
    x, y, w, h = r
    a, b = size
    low, high = (0, 99) if cover else (99, 0)
    return (
        (a * x + low) // 100,
        (b * y + low) // 100,
        (a * (x + w) + high) // 100,
        (b * (y + h) + high) // 100,
    )


def redact(image, crop, masks):
    # Erase before resizing. No color, metadata or interpolation from outside the approved area.
    rgb = image.convert("RGB")
    if "A" in image.getbands() or "transparency" in image.info:
        rgba = image.convert("RGBA")
        rgb = Image.new("RGB", image.size, "white")
        rgb.paste(rgba, mask=rgba.getchannel("A"))
    draw = ImageDraw.Draw(rgb)
    for mask in masks:
        draw.rectangle(bounds(mask, rgb.size, cover=True), fill="black")
    rgb = rgb.crop(bounds(crop, rgb.size, cover=False))
    require(min(rgb.size) >= 24, 422, "INSPECT_SMALL")
    rgb.thumbnail((1280, 1280), Image.Resampling.LANCZOS)
    rgb.info.clear()
    out = io.BytesIO()
    rgb.save(out, format="JPEG", quality=86)
    data = out.getvalue()
    require(0 < len(data) <= MIB, 413, "INSPECT_SIZE")
    # Check the actual outgoing JPEG. A negative barcode scan is not a privacy guarantee.
    try:
        import zxingcpp

        with Image.open(io.BytesIO(data)) as encoded:
            codes = zxingcpp.read_barcodes(encoded.convert("L"))
    except (ImportError, ValueError, RuntimeError, OSError) as exc:
        raise Problem(503, "INSPECT_SCANNER") from exc
    require(not codes, 422, "INSPECT_LABEL")
    return data


def frame(file, ms, duration):
    valid(type(ms) is int and 0 <= ms < duration)
    # Seek from a decoder keyframe. Reject a seek that cannot reach the requested instant.
    with av.open(
        file,
        mode="r",
        format="mov",
        options={
            "enable_drefs": "0",
            "use_absolute_path": "0",
            "protocol_whitelist": "pipe",
        },
    ) as movie:
        stream = movie.streams.video[0]
        stream.cctx.thread_count = 1
        base = stream.start_time or 0
        seek = base + int(ms / 1000 / stream.time_base)
        if ms:
            movie.seek(seek, stream=stream, backward=True, any_frame=False)
        deadline = time.monotonic() + 6
        chosen = None
        position = -1
        for number, item in enumerate(movie.decode(stream)):
            require(
                number < 360
                and time.monotonic() < deadline
                and not item.is_corrupt
                and item.width * item.height <= 9_000_000
                and item.pts is not None,
                422,
                "INSPECT_FRAME",
            )
            at = round((item.pts - base) * stream.time_base * 1000)
            if at > ms and chosen is not None:
                break
            chosen, position = item, at
            if at >= ms:
                break
        require(
            chosen is not None and 0 <= position < duration and abs(position - ms) <= 1000,
            422,
            "INSPECT_FRAME",
        )
        return chosen.to_image(), position


def render(c, doc, claim, selection):
    valid(type(selection) is list and 1 <= len(selection) <= 4)
    sources = {f["id"]: f for f in doc["ship"]["media"]}
    if claim:
        sources.update({f["id"]: f for f in doc["claims"][claim]["intake"]["media"]})
    images, provenance, seen = [], [], set()
    for spec in selection:
        fields(spec, "id ms crop masks")
        valid(type(spec["id"]) is str)
        item = sources.get(spec["id"])
        require(
            item and item["order_no"] == doc["order_no"] and item["claim_no"] in ("", claim),
            404,
            "BIZ_MISSING",
        )
        masks = spec["masks"]
        valid(type(masks) is list and len(masks) <= 12)
        crop = rectangle(spec["crop"], 10)
        masks = [rectangle(m) for m in masks]
        try:
            with media.original(c, item["id"], item["bytes"], item["sha256"]) as file:
                if item["kind"] in ("mp4", "mov"):
                    image, position = frame(file, spec["ms"], item["duration_ms"])
                else:
                    valid(spec["ms"] is None)
                    with Image.open(file, formats=["JPEG", "PNG"]) as raw:
                        require(raw.width * raw.height <= 24_000_000, 422, "BIZ_MEDIA")
                        image = ImageOps.exif_transpose(raw)
                    position = None
                pixels = redact(image, crop, masks)
        except (
            ValueError,
            OSError,
            EOFError,
            OverflowError,
            RuntimeError,
            IndexError,
            av.error.FFmpegError,
            Image.DecompressionBombError,
        ) as exc:
            if isinstance(exc, Problem):
                raise
            raise Problem(422, "INSPECT_FRAME") from exc
        identity = (item["id"], position, tuple(crop))
        require(identity not in seen, 422, "INSPECT_DUPLICATE")
        seen.add(identity)
        images.append(pixels)
        provenance.append(
            dict(
                source=item["sha256"],
                side="RETURN" if item["claim_no"] else "SHIP",
                ms=position,
                sha256=hashlib.sha256(pixels).hexdigest(),
            )
        )
    require(
        {v["side"] for v in provenance} == ({"SHIP", "RETURN"} if claim else {"SHIP"}), 422, "INSPECT_PAIR"
    )
    return images, provenance
