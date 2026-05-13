const enhanceForm = document.getElementById("enhanceForm");
const fileInput = document.getElementById("fileInput");
const presetSelect = document.getElementById("presetSelect");
const exportPresetSelect = document.getElementById("exportPresetSelect");
const widthInput = document.getElementById("widthInput");
const heightInput = document.getElementById("heightInput");
const dpiSelect = document.getElementById("dpiSelect");
const framingSelect = document.getElementById("framingSelect");
const exportPreview = document.getElementById("exportPreview");
const enhanceButton = document.getElementById("enhanceButton");
const selectedFile = document.getElementById("selectedFile");
const statusBox = document.getElementById("statusBox");
const dropzone = document.getElementById("dropzone");

const beforeThumb = document.getElementById("beforeThumb");
const afterThumb = document.getElementById("afterThumb");
const beforeMeta = document.getElementById("beforeMeta");
const afterMeta = document.getElementById("afterMeta");

const compareShell = document.getElementById("compareShell");
const compareBefore = document.getElementById("compareBefore");
const compareAfter = document.getElementById("compareAfter");
const compareSlider = document.getElementById("compareSlider");
const resultMeta = document.getElementById("resultMeta");
const downloadButton = document.getElementById("downloadButton");

let currentOriginalUrl = "";

fileInput.addEventListener("change", () => {
  const [file] = fileInput.files;
  if (!file) {
    resetOriginalState();
    return;
  }

  if (currentOriginalUrl) {
    URL.revokeObjectURL(currentOriginalUrl);
  }

  currentOriginalUrl = URL.createObjectURL(file);
  selectedFile.textContent = file.name;
  beforeThumb.src = currentOriginalUrl;
  compareBefore.src = currentOriginalUrl;
  beforeMeta.textContent = `${file.type || "image"} · ${(file.size / 1024 / 1024).toFixed(2)} MB`;
  statusBox.textContent = "Image loaded. Choose a size and start enhancement.";
  clearResultState();
});

enhanceForm.addEventListener("submit", async (event) => {
  event.preventDefault();

  const [file] = fileInput.files;
  if (!file) {
    statusBox.textContent = "Choose an image first.";
    return;
  }

  const formData = new FormData();
  formData.append("file", file);
  formData.append("preset", presetSelect.value);
  formData.append("export_preset", exportPresetSelect.value);
  formData.append("width_inches", widthInput.value);
  formData.append("height_inches", heightInput.value);
  formData.append("dpi", dpiSelect.value);
  formData.append("framing", framingSelect.value);

  setBusy(true);
  statusBox.textContent = "Enhancing and formatting the export... this can take a bit for large files.";

  try {
    const response = await fetch("/api/enhance", {
      method: "POST",
      body: formData,
    });

    const payload = await response.json();
    if (!response.ok) {
      throw new Error(payload.detail || "Enhancement failed.");
    }

    afterThumb.src = payload.enhanced.url;
    compareAfter.src = payload.enhanced.url;
    compareBefore.src = payload.original.url;
    afterMeta.textContent = `${payload.enhanced.output_width_px} × ${payload.enhanced.output_height_px}`;
    beforeMeta.textContent = `${payload.original.width} × ${payload.original.height}`;

    const cappedNote = payload.enhanced.capped_to_max_side
      ? `<br />8K cap applied: longest side limited to ${payload.enhanced.max_side}px.`
      : "";

    resultMeta.innerHTML = `
      <strong>${payload.enhanced.preset}</strong><br />
      Export: ${payload.enhanced.export_label}<br />
      Requested canvas: ${payload.enhanced.requested_width_px} × ${payload.enhanced.requested_height_px}px at ${payload.enhanced.requested_dpi} DPI<br />
      Final canvas: ${payload.enhanced.output_width_px} × ${payload.enhanced.output_height_px}px<br />
      Physical size: ${payload.enhanced.print_width_in}" × ${payload.enhanced.print_height_in}"<br />
      Effective DPI: ${payload.enhanced.effective_dpi_x} × ${payload.enhanced.effective_dpi_y}<br />
      Framing: ${payload.enhanced.framing}<br />
      Engine: ${payload.enhanced.engine_label}${cappedNote}
    `;

    compareSlider.value = 50;
    updateCompare();

    downloadButton.href = payload.enhanced.download_url;
    downloadButton.classList.remove("disabled");
    statusBox.textContent = payload.message;
  } catch (error) {
    statusBox.textContent = error.message;
  } finally {
    setBusy(false);
  }
});

compareSlider.addEventListener("input", updateCompare);
presetSelect.addEventListener("change", updateExportPreview);
dpiSelect.addEventListener("change", updateExportPreview);
framingSelect.addEventListener("change", updateExportPreview);

exportPresetSelect.addEventListener("change", () => {
  applyPresetDimensions();
  updateExportPreview();
});

[widthInput, heightInput].forEach((input) => {
  input.addEventListener("input", () => {
    exportPresetSelect.value = "custom";
    updateExportPreview();
  });
});

["dragenter", "dragover"].forEach((eventName) => {
  dropzone.addEventListener(eventName, (event) => {
    event.preventDefault();
    dropzone.classList.add("is-dragging");
  });
});

["dragleave", "drop"].forEach((eventName) => {
  dropzone.addEventListener(eventName, (event) => {
    event.preventDefault();
    dropzone.classList.remove("is-dragging");
  });
});

dropzone.addEventListener("drop", (event) => {
  const file = event.dataTransfer?.files?.[0];
  if (!file) {
    return;
  }

  const transfer = new DataTransfer();
  transfer.items.add(file);
  fileInput.files = transfer.files;
  fileInput.dispatchEvent(new Event("change"));
});

applyPresetDimensions();
updateExportPreview();

function applyPresetDimensions() {
  const selectedOption = exportPresetSelect.selectedOptions[0];
  if (!selectedOption || exportPresetSelect.value === "custom") {
    return;
  }

  widthInput.value = selectedOption.dataset.width || widthInput.value;
  heightInput.value = selectedOption.dataset.height || heightInput.value;
}

function updateExportPreview() {
  const width = Number.parseFloat(widthInput.value);
  const height = Number.parseFloat(heightInput.value);
  const dpi = Number.parseInt(dpiSelect.value, 10);
  const maxSide = Number.parseInt(presetSelect.selectedOptions[0]?.dataset.maxSide || "7680", 10);

  if (!Number.isFinite(width) || !Number.isFinite(height) || width <= 0 || height <= 0) {
    exportPreview.textContent = "Enter a valid width and height to preview the export canvas.";
    return;
  }

  const requestedWidth = Math.max(1, Math.round(width * dpi));
  const requestedHeight = Math.max(1, Math.round(height * dpi));
  const longestSide = Math.max(requestedWidth, requestedHeight);
  const scaleRatio = Math.min(1, maxSide / longestSide);
  const outputWidth = Math.max(1, Math.round(requestedWidth * scaleRatio));
  const outputHeight = Math.max(1, Math.round(requestedHeight * scaleRatio));

  if (scaleRatio < 1) {
    exportPreview.textContent = `Requested canvas: ${requestedWidth} × ${requestedHeight}px at ${dpi} DPI. Final export will be capped to ${outputWidth} × ${outputHeight}px because ${presetSelect.selectedOptions[0].textContent.split("·")[0].trim()} allows a maximum side of ${maxSide}px.`;
    return;
  }

  exportPreview.textContent = `Requested canvas: ${requestedWidth} × ${requestedHeight}px at ${dpi} DPI. Final export will stay at this size.`;
}

function updateCompare() {
  compareShell.style.setProperty("--compare", `${compareSlider.value}%`);
}

function setBusy(isBusy) {
  enhanceButton.disabled = isBusy;
  fileInput.disabled = isBusy;
  presetSelect.disabled = isBusy;
  exportPresetSelect.disabled = isBusy;
  widthInput.disabled = isBusy;
  heightInput.disabled = isBusy;
  dpiSelect.disabled = isBusy;
  framingSelect.disabled = isBusy;
  enhanceButton.textContent = isBusy ? "Enhancing..." : "Enhance Image";
}

function clearResultState() {
  afterThumb.removeAttribute("src");
  compareAfter.removeAttribute("src");
  afterMeta.textContent = "Run enhancement";
  resultMeta.textContent = "Enhancement results will appear here.";
  downloadButton.href = "#";
  downloadButton.classList.add("disabled");
}

function resetOriginalState() {
  if (currentOriginalUrl) {
    URL.revokeObjectURL(currentOriginalUrl);
    currentOriginalUrl = "";
  }

  selectedFile.textContent = "No file selected";
  beforeThumb.removeAttribute("src");
  compareBefore.removeAttribute("src");
  beforeMeta.textContent = "No preview yet";
  clearResultState();
}
