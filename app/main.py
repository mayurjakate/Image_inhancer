from __future__ import annotations

from pathlib import Path
import uuid

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from PIL import Image

from app.engine import (
    EngineNotConfiguredError,
    EnhancementFailedError,
    enhance_image,
    get_engine_status,
    list_export_presets,
    list_presets,
    resolve_export_spec,
)


ROOT_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = ROOT_DIR / "app" / "static"
TEMPLATE_DIR = ROOT_DIR / "app" / "templates"
STORAGE_DIR = ROOT_DIR / "storage"
UPLOADS_DIR = STORAGE_DIR / "uploads"
RESULTS_DIR = STORAGE_DIR / "results"

UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Image Enhancer 8K", version="1.1.0")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.mount("/media", StaticFiles(directory=STORAGE_DIR), name="media")
templates = Jinja2Templates(directory=TEMPLATE_DIR)


@app.get("/", response_class=HTMLResponse)
async def home(request: Request) -> HTMLResponse:
    engine_status = get_engine_status()
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "presets": list_presets(),
            "export_presets": list_export_presets(),
            "engine_ready": bool(engine_status["ready"]),
            "engine_detail": engine_status["detail"],
            "engine_label": engine_status["label"],
        },
    )


@app.post("/api/enhance")
async def enhance(
    file: UploadFile = File(...),
    preset: str = Form("8k"),
    export_preset: str = Form("portfolio_12x9"),
    width_inches: str = Form("12"),
    height_inches: str = Form("9"),
    dpi: str = Form("300"),
    framing: str = Form("fit"),
) -> JSONResponse:
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Please upload a valid image file.")

    extension = _pick_extension(file.filename or "upload.png")
    upload_name = f"{uuid.uuid4().hex}{extension}"
    upload_path = UPLOADS_DIR / upload_name

    try:
        with upload_path.open("wb") as buffer:
            while chunk := await file.read(1024 * 1024):
                buffer.write(chunk)
    finally:
        await file.close()

    try:
        with Image.open(upload_path) as original_image:
            original_width, original_height = original_image.size
    except Exception as exc:
        upload_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="The selected file could not be opened as an image.") from exc

    try:
        export_spec = resolve_export_spec(export_preset, width_inches, height_inches, dpi, framing)
        result = enhance_image(upload_path, preset, export_spec)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except EngineNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except EnhancementFailedError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return JSONResponse(
        {
            "message": "Enhancement finished.",
            "original": {
                "url": f"/media/uploads/{upload_name}",
                "width": original_width,
                "height": original_height,
                "name": file.filename or upload_name,
            },
            "enhanced": {
                "url": f"/media/results/{result['output_name']}",
                "download_url": f"/download/{result['output_name']}",
                "width": result["width"],
                "height": result["height"],
                "preset": result["preset"],
                "engine_label": result["engine_label"],
                "device": result["device"],
                "export_label": result["export_label"],
                "print_width_in": result["print_width_in"],
                "print_height_in": result["print_height_in"],
                "requested_dpi": result["requested_dpi"],
                "effective_dpi_x": result["effective_dpi_x"],
                "effective_dpi_y": result["effective_dpi_y"],
                "framing": result["framing"],
                "requested_width_px": result["requested_width_px"],
                "requested_height_px": result["requested_height_px"],
                "output_width_px": result["output_width_px"],
                "output_height_px": result["output_height_px"],
                "capped_to_max_side": result["capped_to_max_side"],
                "max_side": result["max_side"],
            },
        }
    )


@app.get("/download/{filename}")
async def download(filename: str) -> FileResponse:
    target = (RESULTS_DIR / filename).resolve()

    if RESULTS_DIR.resolve() not in target.parents or not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="Enhanced image not found.")

    return FileResponse(
        target,
        media_type="image/png",
        filename=f"enhanced-{filename}",
    )


def _pick_extension(filename: str) -> str:
    extension = Path(filename).suffix.lower()
    allowed = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff"}
    return extension if extension in allowed else ".png"
