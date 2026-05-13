# Image Enhancer 8K

A compact local web app that lets you:

- choose an image from your disk
- enhance it with the official Python Real-ESRGAN pipeline
- compare before and after in the browser
- export the result to custom print sizes and paper ratios
- download the enhanced PNG

## Why this stack

- **FastAPI** keeps the app small and easy to run.
- **Real-ESRGAN + PyTorch** is stronger for a Mac and Windows workflow because it avoids the Vulkan NCNN crash path and can use `mps`, `cuda`, or CPU.
- The **8K Ready** mode keeps the final output within a longest side of `7680px`.
- The export layer lets you target exact paper sizes like `12 x 9`, `8.5 x 11`, `5.5 x 8.5`, `8.5 x 8.5`, `6 x 6`, and `4 x 9`.

## Setup

Use **Python 3.10+** for the smoothest Mac and Windows setup.

### 1. Create a virtual environment

macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Windows PowerShell:

```powershell
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
```

### 2. Install Python dependencies

```bash
pip install -r requirements.txt
```

If you want a Windows NVIDIA build, install the matching PyTorch CUDA wheel from the official PyTorch installer first, then run the command above.

### 3. Download the Real-ESRGAN model weights

```bash
python scripts/bootstrap_realesrgan.py
```

If you already have the model file somewhere else, you can point the app to it with:

```bash
export REALESRGAN_WEIGHTS="/absolute/path/to/RealESRGAN_x4plus.pth"
```

## Run

```bash
uvicorn app.main:app --reload
```

Then open [http://127.0.0.1:8000](http://127.0.0.1:8000).

## GitHub Ready

This repository is set up so you should commit:

- `app/`
- `scripts/`
- `requirements.txt`
- `README.md`
- `.gitignore`
- `storage/uploads/.gitkeep`
- `storage/results/.gitkeep`
- `weights/.gitkeep`

You should not commit:

- `.venv/`
- generated uploads in `storage/uploads/`
- generated results in `storage/results/`
- downloaded model weights in `weights/*.pth`
- temporary vendor downloads

If you already staged generated files before adding the `.gitignore`, unstage them with:

```bash
git rm --cached -r .venv storage/uploads storage/results weights vendor/.tmp-realesrgan
```

## Run On Another System

After cloning this project on another Mac or Windows machine:

### macOS

```bash
git clone <your-repo-url>
cd Image_inhancer
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/bootstrap_realesrgan.py
uvicorn app.main:app --reload
```

### Windows PowerShell

```powershell
git clone <your-repo-url>
cd Image_inhancer
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts/bootstrap_realesrgan.py
uvicorn app.main:app --reload
```

Then open [http://127.0.0.1:8000](http://127.0.0.1:8000).

### Notes For Another System

- The first run downloads the Real-ESRGAN model into `weights/`.
- On Windows with an NVIDIA GPU, install the matching CUDA-enabled PyTorch build first, then run `pip install -r requirements.txt`.
- If enhancement is slow on a lower-memory machine, set `REALESRGAN_TILE=128` or `REALESRGAN_TILE=256` before starting the app.

## Export Sizes

The UI now supports:

- `Custom Size`: type any width and height in inches
- `Portfolio 12 x 9`
- `Standard Letter 8.5 x 11`
- `Digest 5.5 x 8.5`
- `Square 8.5 x 8.5`
- `Square 6 x 6`
- `Slim Jim 4 x 9`

You can also choose:

- `DPI`: 150, 300, 450, or 600
- `Framing`: `Fit inside canvas` or `Fill and crop`

If the requested canvas would exceed the selected enhancement mode, the app scales it down to stay within that mode's maximum side while preserving the chosen ratio.

## Modes

- `Balanced x2`: quicker enhancement for smaller jobs
- `Strong x4`: stronger upscale and detail recovery
- `8K Ready`: strongest mode with output capped to an 8K-ready canvas

## Notes

- First runs on large images can take time.
- The backend automatically chooses `cuda`, `mps`, or CPU depending on your machine.
- Output is saved as PNG in `storage/results/`.
- The app serves uploaded and enhanced images locally for preview purposes.

## Troubleshooting

- If your Windows machine has an NVIDIA GPU, use the official PyTorch install selector to choose the CUDA wheel that matches your system before installing the rest of the requirements.
- If enhancement is too slow, set `REALESRGAN_TILE=128` or `REALESRGAN_TILE=256` to reduce memory use on weaker machines.
