"""What ComfyUI has to do with Wan 2.2 TI2V 5B: make a video, or the pictures of a style.

The nodes and values are those of the template ``video_wan2_2_5B_ti2v`` that comes with
ComfyUI, so what works there by hand works from here too.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, Literal, get_args

Ratio = Literal["9:16", "16:9", "1:1"]
Quality = Literal["draft", "full"]

#: The model wants multiples of 32.
SIZES: dict[Quality, dict[Ratio, tuple[int, int]]] = {
    "draft": {"9:16": (480, 832), "16:9": (832, 480), "1:1": (640, 640)},
    "full": {"9:16": (704, 1280), "16:9": (1280, 704), "1:1": (960, 960)},
}
FPS = 24
MIN_SECONDS, MAX_SECONDS = 2, 5

#: What the template asks the model to avoid. In Chinese, as the model was trained: garish
#: colours, overexposure, a still picture, blur, subtitles, and bodies that are not right.
#: Without its words for "style", "work", "painting", and "picture", which work against a style.
AVOID = (
    "色调艳丽，过曝，静态，细节模糊不清，字幕，静止，整体发灰，"  # noqa: RUF001
    "最差质量，低质量，JPEG压缩残留，丑陋的，残缺的，多余的手指，画得不好的手部，"  # noqa: RUF001
    "画得不好的脸部，畸形的，毁容的，形态畸形的肢体，手指融合，静止不动的画面，"  # noqa: RUF001
    "杂乱的背景，三条腿，背景人很多，倒着走"  # noqa: RUF001
)

#: The node whose result is the video.
SAVE = "save"
#: For the pictures of a style. They are square, like the examples in the app.
PICTURE_SIZE = (960, 960)

Part = Literal["model", "text", "vae"]


@dataclass(frozen=True)
class ModelFile:
    #: The node that loads it, and the field with its name.
    node: str
    field: str
    #: How the name of a usable file starts. The rest says how precise it is.
    starts: str
    #: What to download.
    name: str


FILES: dict[Part, ModelFile] = {
    "model": ModelFile(
        "UNETLoader", "unet_name", "wan2.2_ti2v_5b", "wan2.2_ti2v_5B_fp16.safetensors"
    ),
    "text": ModelFile(
        "CLIPLoader", "clip_name", "umt5_xxl", "umt5_xxl_fp8_e4m3fn_scaled.safetensors"
    ),
    "vae": ModelFile("VAELoader", "vae_name", "wan2.2_vae", "wan2.2_vae.safetensors"),
}

#: The others are as old as ComfyUI itself.
NEEDED_NODES = ("Wan22ImageToVideoLatent", "CreateVideo", "SaveVideo")


def choose(part: Part, names: Iterable[str]) -> str | None:
    """The file to use, as ComfyUI calls it. It can be in a folder, written with / or \\."""
    wanted = FILES[part]
    usable = [
        name
        for name in names
        if name.replace("\\", "/").rsplit("/", 1)[-1].lower().startswith(wanted.starts)
    ]
    # The one of the template first, and otherwise always the same one.
    return min(usable, key=lambda name: (not name.endswith(wanted.name), name), default=None)


def frames(seconds: int) -> int:
    """The model makes frames in groups of four, after the first."""
    return seconds * FPS + 1


def picture_node(number: int) -> str:
    return f"picture-{number}"


def _node(kind: str, **inputs: Any) -> dict[str, Any]:
    return {"class_type": kind, "inputs": inputs}


def _loaders(files: dict[Part, str], size: tuple[int, int], length: int) -> dict[str, Any]:
    """Everything before the description counts."""
    width, height = size
    return {
        "model": _node("UNETLoader", unet_name=files["model"], weight_dtype="default"),
        "text": _node("CLIPLoader", clip_name=files["text"], type="wan", device="default"),
        "vae": _node("VAELoader", vae_name=files["vae"]),
        "sampling": _node("ModelSamplingSD3", model=["model", 0], shift=8.0),
        "avoid": _node("CLIPTextEncode", clip=["text", 0], text=AVOID),
        "empty": _node(
            "Wan22ImageToVideoLatent",
            vae=["vae", 0],
            width=width,
            height=height,
            length=length,
            batch_size=1,
        ),
    }


def _sampler(wanted: str, seed: int) -> dict[str, Any]:
    return _node(
        "KSampler",
        model=["sampling", 0],
        positive=[wanted, 0],
        negative=["avoid", 0],
        latent_image=["empty", 0],
        seed=seed,
        steps=20,
        cfg=5.0,
        sampler_name="uni_pc",
        scheduler="simple",
        denoise=1.0,
    )


def in_style(look: str, text: str) -> str:
    """The style comes first: that is where a model looks most."""
    return f"{look.rstrip(' .')}. {text}"


def build_pictures(
    look: str, subjects: Iterable[str], *, seed: int, files: dict[Part, str]
) -> dict[str, Any]:
    """One picture per subject: videos of a single frame."""
    work = _loaders(files, PICTURE_SIZE, 1)
    for number, subject in enumerate(subjects, start=1):
        wanted, sampler, decoded = (f"{name}-{number}" for name in ("wanted", "sampler", "decoded"))
        work[wanted] = _node("CLIPTextEncode", clip=["text", 0], text=in_style(look, subject))
        work[sampler] = _sampler(wanted, seed)
        work[decoded] = _node("VAEDecode", samples=[sampler, 0], vae=["vae", 0])
        # ComfyUI throws these away by itself, so its folder does not fill up.
        work[picture_node(number)] = _node("PreviewImage", images=[decoded, 0])
    return work


def build(
    prompt: str,
    *,
    ratio: Ratio,
    seconds: int,
    quality: Quality,
    seed: int,
    files: dict[Part, str],
) -> dict[str, Any]:
    return _loaders(files, SIZES[quality][ratio], frames(seconds)) | {
        "wanted": _node("CLIPTextEncode", clip=["text", 0], text=prompt),
        "sampler": _sampler("wanted", seed),
        "pictures": _node("VAEDecode", samples=["sampler", 0], vae=["vae", 0]),
        "video": _node("CreateVideo", images=["pictures", 0], fps=float(FPS)),
        SAVE: _node(
            "SaveVideo",
            video=["video", 0],
            filename_prefix="trendknip/video",
            format="auto",
            codec="auto",
        ),
    }


PARTS: tuple[Part, ...] = get_args(Part)
