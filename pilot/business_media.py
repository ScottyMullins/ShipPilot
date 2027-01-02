"""Bounded, local-only inspection of original files. No transcoding of source bytes."""

import hashlib
import warnings
from contextlib import contextmanager
from tempfile import SpooledTemporaryFile

import av
from PIL import Image

from core.common import Problem, require

CHUNK = 512 * 1024
LIMIT = 128 * 1024**2
IMAGE_LIMIT = 16 * 1024**2
MIMES = {"jpg": "image/jpeg", "png": "image/png", "mp4": "video/mp4", "mov": "video/quicktime"}


@contextmanager
def original(c, uid, size, expected):
    with SpooledTemporaryFile(max_size=2*CHUNK) as file:
        from pilot.vault import location
        store = location(c, uid)
        if store:
            try:
                store.decode(uid, size, expected, file)
            except Problem:
                raise
            except Exception as exc:
                raise Problem(503, "VAULT_READ") from exc
            yield file
            return
        from pilot.object_store import MAXIMUM, bound
        max_size=MAXIMUM if bound(c) else LIMIT
        checksum = hashlib.sha256()
        with c.cursor(name="working_original") as rows:
            rows.execute("select part,body from ship_business.biz_part where upload=%s order by part", (uid,))
            rows.itersize = 2
            for i, (pos, data) in enumerate(rows):
                require(i == pos and len(data) == min(CHUNK, size-file.tell()), 409, "BIZ_PARTS")
                file.write(data)
                checksum.update(data)
                require(file.tell() <= max_size, 413, "BIZ_SIZE")
        require(file.tell() == size and checksum.hexdigest() == expected, 409, "BIZ_DIGEST")
        file.seek(0)
        yield file


def inspect(file, kind):
    def valid(ok):
        require(ok, 422, "BIZ_MEDIA")

    try:
        if kind in ("jpg", "png"):
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(file, formats=["JPEG","PNG"]) as im:
                    valid(im.format == ("JPEG" if kind == "jpg" else "PNG") and
                          im.width * im.height <= 24000000 and getattr(im, "n_frames", 1) == 1)
                    im.verify()
                file.seek(0)
                with Image.open(file, formats=["JPEG","PNG"]) as im:
                    im.load()
                    return dict(width=im.width, height=im.height)
        valid(kind in ("mp4","mov") and file.read(8)[4:] == b"ftyp")
        file.seek(0)
        with av.open(file, mode="r", format="mov", options={"enable_drefs":"0", "use_absolute_path":"0",
                                                  "protocol_whitelist":"pipe"}) as movie:
            valid(len(movie.streams.video)==1 and movie.duration is not None and
                  0 < movie.duration <= 900*av.time_base)
            video = movie.streams.video[0]
            ctx = video.cctx
            valid(ctx.name in ("h264", "hevc", "mpeg4", "av1", "vp9") and
                  0 < ctx.width <= 4096 and 0 < ctx.height <= 4096 and ctx.width*ctx.height <= 9000000)
            ctx.thread_count = 1
            packet_count = 0
            decoded = False
            # Inspect the entire packet table and require an actual, decodable first picture.
            for packet in movie.demux(video):
                if packet.size:
                    valid(not packet.is_corrupt and packet.size <= IMAGE_LIMIT and packet_count < 90000)
                    packet_count += 1
                if not decoded:
                    decoded = any(not frame.is_corrupt for frame in packet.decode())
            valid(decoded and packet_count and (not video.frames or packet_count == video.frames))
            return dict(width=ctx.width, height=ctx.height, duration_ms=movie.duration//1000,
                        codec=ctx.name)
    except (ValueError, OSError, SyntaxError, EOFError, OverflowError, IndexError, RuntimeError,
            Image.DecompressionBombWarning, Image.DecompressionBombError, av.error.FFmpegError) as exc:
        raise Problem(422, "BIZ_MEDIA") from exc
