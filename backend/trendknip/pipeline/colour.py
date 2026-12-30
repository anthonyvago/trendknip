"""Bring any source to the colours of an ordinary HD video.

BT.709 in limited range is what every player assumes. The labels are written along, so
no player has to guess either.
"""

from __future__ import annotations

from .ffmpeg import HDR_TRANSFERS, MediaInfo

#: Labels of the result, as ffmpeg options for the encoder.
OUTPUT_ARGS = (
    *("-colorspace", "bt709", "-color_primaries", "bt709"),
    *("-color_trc", "bt709", "-color_range", "tv"),
)

_LABELS = "setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv"

#: What ffprobe calls a matrix, and what the scale filter calls it.
_MATRICES = {
    "bt709": "bt709",
    "bt470bg": "bt601",
    "smpte170m": "bt601",
    "fcc": "fcc",
    "smpte240m": "smpte240m",
    "bt2020nc": "bt2020",
    "bt2020c": "bt2020",
}

#: Below this height an unlabelled video is standard definition, which used BT.601.
HD_HEIGHT = 720


def normalise(info: MediaInfo) -> str:
    """Filters that end in 8-bit BT.709 in limited range."""
    return _from_hdr(info) if info.is_hdr else _from_sdr(info)


def _from_sdr(info: MediaInfo) -> str:
    if (info.pixel_format or "").startswith(("rgb", "bgr", "gbr", "argb", "abgr", "0rgb", "pal")):
        # Stays RGB until here, so the conversion happens in one known step.
        return f"format=gbrp,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,{_LABELS}"
    matrix = _MATRICES.get(info.matrix or "")
    if matrix is None:
        matrix = "bt601" if (info.height or 0) < HD_HEIGHT else "bt709"
    full = info.full_range or (info.pixel_format or "").startswith("yuvj")
    if matrix == "bt709" and not full:
        return f"format=yuv420p,{_LABELS}"
    return (
        f"scale=in_color_matrix={matrix}:in_range={'pc' if full else 'tv'}"
        ":out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int"
        f",format=yuv420p,{_LABELS}"
    )


def _from_hdr(info: MediaInfo) -> str:
    # Phones and editors often write only a part of the labels, and zscale refuses to
    # guess. HDR video is always BT.2020 in practice.
    known = {
        "color_primaries": info.primaries or "bt2020",
        "colorspace": info.matrix or "bt2020nc",
        "color_trc": info.transfer or HDR_TRANSFERS[0],
        "range": "pc" if info.full_range else "tv",
    }
    labels = ":".join(f"{name}={value}" for name, value in known.items())
    return (
        f"setparams={labels},zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,"
        "tonemap=tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,"
        f"format=yuv420p,{_LABELS}"
    )
