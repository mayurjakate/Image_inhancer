from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import importlib
import os
import shutil
import sys
import urllib.request
import uuid
import warnings

import numpy as np
from PIL import Image, ImageOps


ROOT_DIR = Path(__file__).resolve().parent.parent
RESULTS_DIR = ROOT_DIR / "storage" / "results"
WEIGHTS_DIR = ROOT_DIR / "weights"
MODEL_NAME = "RealESRGAN_x4plus"
MODEL_URL = "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth"


@dataclass(frozen=True)
class EnhancementPreset:
    key: str
    label: str
    description: str
    scale: int
    max_side: int


@dataclass(frozen=True)
class ExportPreset:
    key: str
    label: str
    description: str
    width_in: float
    height_in: float


@dataclass(frozen=True)
class ExportSpec:
    preset_key: str
    label: str
    width_in: float
    height_in: float
    dpi: int
    framing: str


PRESETS: dict[str, EnhancementPreset] = {
    "balanced": EnhancementPreset(
        key="balanced",
        label="Balanced x2",
        description="Cleaner detail recovery with a smaller output size.",
        scale=2,
        max_side=4096,
    ),
    "strong": EnhancementPreset(
        key="strong",
        label="Strong x4",
        description="Full Real-ESRGAN restoration for sharper texture recovery.",
        scale=4,
        max_side=6144,
    ),
    "8k": EnhancementPreset(
        key="8k",
        label="8K Ready",
        description="Real-ESRGAN x4 output with a final longest side capped at 7680px.",
        scale=4,
        max_side=7680,
    ),
}

EXPORT_PRESETS: dict[str, ExportPreset] = {
    "custom": ExportPreset(
        key="custom",
        label="Custom Size",
        description="Type any width and height in inches.",
        width_in=12.0,
        height_in=9.0,
    ),
    "portfolio_12x9": ExportPreset(
        key="portfolio_12x9",
        label="Portfolio 12 x 9",
        description="Wide presentation layout for posters and spreads.",
        width_in=12.0,
        height_in=9.0,
    ),
    "standard_letter": ExportPreset(
        key="standard_letter",
        label="Standard Letter 8.5 x 11",
        description="Best for detailed, large documents and printable art.",
        width_in=8.5,
        height_in=11.0,
    ),
    "digest": ExportPreset(
        key="digest",
        label="Digest 5.5 x 8.5",
        description="Portable size that works well for manuals and handouts.",
        width_in=5.5,
        height_in=8.5,
    ),
    "square_large": ExportPreset(
        key="square_large",
        label="Square 8.5 x 8.5",
        description="Modern square layout for social and product visuals.",
        width_in=8.5,
        height_in=8.5,
    ),
    "square_compact": ExportPreset(
        key="square_compact",
        label="Square 6 x 6",
        description="Compact square format for cards and small booklets.",
        width_in=6.0,
        height_in=6.0,
    ),
    "slim_jim": ExportPreset(
        key="slim_jim",
        label="Slim Jim 4 x 9",
        description="Tall brochure-friendly layout for menus and flyers.",
        width_in=4.0,
        height_in=9.0,
    ),
}


class EngineNotConfiguredError(RuntimeError):
    """Raised when the Python Real-ESRGAN runtime is unavailable."""


class EnhancementFailedError(RuntimeError):
    """Raised when enhancement fails."""


def list_presets() -> list[EnhancementPreset]:
    return list(PRESETS.values())


def list_export_presets() -> list[ExportPreset]:
    return list(EXPORT_PRESETS.values())


def get_preset(preset_key: str) -> EnhancementPreset:
    try:
        return PRESETS[preset_key]
    except KeyError as exc:
        raise ValueError(f"Unknown preset '{preset_key}'.") from exc


def resolve_export_spec(
    export_preset_key: str,
    width_inches: str | float | int,
    height_inches: str | float | int,
    dpi: str | float | int,
    framing: str,
) -> ExportSpec:
    if framing not in {"fit", "fill"}:
        raise ValueError("Framing must be either 'fit' or 'fill'.")

    export_preset = EXPORT_PRESETS.get(export_preset_key)
    if export_preset is None:
        raise ValueError(f"Unknown export preset '{export_preset_key}'.")

    export_dpi = _parse_dpi(dpi)

    if export_preset_key == "custom":
        width_value = _parse_inches(width_inches, "width")
        height_value = _parse_inches(height_inches, "height")
        label = f'Custom {width_value:g}" x {height_value:g}"'
    else:
        width_value = export_preset.width_in
        height_value = export_preset.height_in
        label = export_preset.label

    return ExportSpec(
        preset_key=export_preset_key,
        label=label,
        width_in=width_value,
        height_in=height_value,
        dpi=export_dpi,
        framing=framing,
    )


def get_engine_status() -> dict[str, str | bool]:
    try:
        torch, _, _ = _runtime_modules()
    except Exception as exc:  # pragma: no cover - defensive status path
        return {
            "ready": False,
            "device": "unavailable",
            "label": "Python runtime missing",
            "detail": str(exc),
        }

    device = _detect_device(torch)
    weights_path = _weights_path()
    detail = f"{MODEL_NAME} on {device.upper()}"

    if not weights_path.exists():
        detail = f"{detail} · weights download on first run"

    return {
        "ready": True,
        "device": device,
        "label": "Python engine ready",
        "detail": detail,
    }


def enhance_image(input_path: Path, preset_key: str, export_spec: ExportSpec) -> dict[str, str | int | float | bool]:
    preset = get_preset(preset_key)
    torch, _, _ = _runtime_modules()
    device = _detect_device(torch)
    upsampler = _get_upsampler(device)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    job_id = uuid.uuid4().hex
    raw_output = RESULTS_DIR / f"{job_id}-raw.png"
    final_output = RESULTS_DIR / f"{job_id}.png"

    image = np.array(Image.open(input_path).convert("RGB"))[:, :, ::-1]

    try:
        output, _ = upsampler.enhance(image, outscale=preset.scale)
    except Exception as exc:
        raise EnhancementFailedError(str(exc) or "Real-ESRGAN failed during inference.") from exc

    Image.fromarray(output[:, :, ::-1]).save(raw_output, format="PNG", optimize=True)
    export_result = _export_to_canvas(raw_output, final_output, export_spec, preset.max_side)
    raw_output.unlink(missing_ok=True)

    return {
        "job_id": job_id,
        "output_name": final_output.name,
        "width": export_result["output_width"],
        "height": export_result["output_height"],
        "preset": preset.label,
        "engine_label": f"{MODEL_NAME} on {device.upper()}",
        "device": device,
        "export_label": export_spec.label,
        "print_width_in": export_spec.width_in,
        "print_height_in": export_spec.height_in,
        "requested_dpi": export_spec.dpi,
        "effective_dpi_x": export_result["effective_dpi_x"],
        "effective_dpi_y": export_result["effective_dpi_y"],
        "framing": export_spec.framing,
        "requested_width_px": export_result["requested_width"],
        "requested_height_px": export_result["requested_height"],
        "output_width_px": export_result["output_width"],
        "output_height_px": export_result["output_height"],
        "capped_to_max_side": export_result["capped"],
        "max_side": preset.max_side,
    }


def ensure_model_weights() -> Path:
    weights_path = _weights_path()
    if weights_path.exists():
        return weights_path

    weights_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = weights_path.with_suffix(".part")
    request = urllib.request.Request(
        os.getenv("REALESRGAN_MODEL_URL", MODEL_URL),
        headers={"User-Agent": "Image-Enhancer/1.0"},
    )

    try:
        with urllib.request.urlopen(request, timeout=180) as response, temp_path.open("wb") as handle:
            shutil.copyfileobj(response, handle)
        temp_path.replace(weights_path)
    except Exception as exc:
        temp_path.unlink(missing_ok=True)
        raise EngineNotConfiguredError(
            "Model weights are missing and could not be downloaded. "
            "Run `python scripts/bootstrap_realesrgan.py` while online, or set "
            "`REALESRGAN_WEIGHTS` to an existing `.pth` file."
        ) from exc

    return weights_path


def _weights_path() -> Path:
    env_path = os.getenv("REALESRGAN_WEIGHTS")
    if env_path:
        return Path(env_path).expanduser().resolve()
    return WEIGHTS_DIR / f"{MODEL_NAME}.pth"


def _detect_device(torch_module) -> str:
    if torch_module.cuda.is_available():
        return "cuda"
    if hasattr(torch_module.backends, "mps") and torch_module.backends.mps.is_available():
        return "mps"
    return "cpu"


def _preferred_tile(device: str) -> int:
    env_tile = os.getenv("REALESRGAN_TILE")
    if env_tile:
        try:
            return max(0, int(env_tile))
        except ValueError:
            pass

    if device == "cuda":
        return 0
    if device == "mps":
        return 256
    return 256


def _runtime_modules():
    _install_runtime_compat()
    _silence_runtime_warnings()

    import torch
    from basicsr.archs.rrdbnet_arch import RRDBNet
    from realesrgan import RealESRGANer

    return torch, RRDBNet, RealESRGANer


@lru_cache(maxsize=3)
def _get_upsampler(device: str):
    torch, RRDBNet, RealESRGANer = _runtime_modules()
    weights_path = ensure_model_weights()
    model = RRDBNet(num_in_ch=3, num_out_ch=3, num_feat=64, num_block=23, num_grow_ch=32, scale=4)

    return RealESRGANer(
        scale=4,
        model_path=str(weights_path),
        model=model,
        tile=_preferred_tile(device),
        tile_pad=10,
        pre_pad=0,
        half=device == "cuda",
        device=torch.device(device),
    )


def _install_runtime_compat() -> None:
    module_name = "torchvision.transforms.functional_tensor"
    if module_name in sys.modules:
        return

    try:
        importlib.import_module(module_name)
    except ModuleNotFoundError:
        sys.modules[module_name] = importlib.import_module("torchvision.transforms._functional_tensor")


def _silence_runtime_warnings() -> None:
    warnings.filterwarnings(
        "ignore",
        message=r"urllib3 v2 only supports OpenSSL 1\.1\.1\+.*",
    )


def _parse_inches(value: str | float | int, label: str) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Enter a valid {label} in inches.") from exc

    if parsed <= 0:
        raise ValueError(f"{label.capitalize()} must be greater than 0.")
    if parsed > 60:
        raise ValueError(f"{label.capitalize()} is too large. Keep it at 60 inches or less.")
    return parsed


def _parse_dpi(value: str | float | int) -> int:
    try:
        parsed = int(float(value))
    except (TypeError, ValueError) as exc:
        raise ValueError("Enter a valid DPI value.") from exc

    if parsed < 72 or parsed > 1200:
        raise ValueError("DPI must be between 72 and 1200.")
    return parsed


def _export_to_canvas(
    input_path: Path,
    output_path: Path,
    export_spec: ExportSpec,
    max_side: int,
) -> dict[str, int | float | bool]:
    requested_width = max(1, round(export_spec.width_in * export_spec.dpi))
    requested_height = max(1, round(export_spec.height_in * export_spec.dpi))
    longest_side = max(requested_width, requested_height)
    scale_ratio = min(1.0, max_side / float(longest_side))

    output_width = max(1, round(requested_width * scale_ratio))
    output_height = max(1, round(requested_height * scale_ratio))
    capped = scale_ratio < 1.0

    effective_dpi_x = output_width / export_spec.width_in
    effective_dpi_y = output_height / export_spec.height_in

    with Image.open(input_path) as source_image:
        source_image = source_image.convert("RGB")

        if export_spec.framing == "fill":
            rendered = ImageOps.fit(
                source_image,
                (output_width, output_height),
                method=Image.Resampling.LANCZOS,
                centering=(0.5, 0.5),
            )
        else:
            contained = ImageOps.contain(
                source_image,
                (output_width, output_height),
                method=Image.Resampling.LANCZOS,
            )
            rendered = Image.new("RGB", (output_width, output_height), "white")
            offset = (
                (output_width - contained.width) // 2,
                (output_height - contained.height) // 2,
            )
            rendered.paste(contained, offset)

        rendered.save(
            output_path,
            format="PNG",
            optimize=True,
            dpi=(round(effective_dpi_x), round(effective_dpi_y)),
        )

    return {
        "requested_width": requested_width,
        "requested_height": requested_height,
        "output_width": output_width,
        "output_height": output_height,
        "effective_dpi_x": round(effective_dpi_x, 2),
        "effective_dpi_y": round(effective_dpi_y, 2),
        "capped": capped,
    }
