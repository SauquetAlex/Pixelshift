const form = document.getElementById("form");
const generateButton = document.getElementById("generate");
const statusEl = document.getElementById("status");
const progressEl = document.getElementById("progress");
const engineStatusEl = document.getElementById("engine-status");
const engineFillEl = document.getElementById("engine-fill");
const emptyEl = document.getElementById("empty");
const resultFootEl = document.getElementById("result-foot");
const gifEl = document.getElementById("gif");
const timeEl = document.getElementById("time");
const downloadEl = document.getElementById("download");

// Label and share of the engine loading bar for each stage.
const LOADING = {
  runtime: { label: "Loading Python…", start: 0, end: 0.3 },
  packages: { label: "Loading libraries…", start: 0.3, end: 0.85 },
  pixelshift: { label: "Loading PixelShift…", start: 0.85, end: 1 },
};

const EXAMPLES = { source: "examples/flamingo.png", target: "examples/panther.png" };

function setStatus(text, className = "") {
  statusEl.textContent = text;
  statusEl.className = className;
}

// Sliders: each one has a number box (id + "-value") to type an exact value,
// and tick labels under its datalist values. The box holds the value that is sent.
// A slider marked data-log2 moves in powers of 2: its value is log2 of the box value.
for (const slider of form.querySelectorAll('input[type="range"]')) {
  const box = document.getElementById(`${slider.id}-value`);
  const log2 = slider.hasAttribute("data-log2");
  slider.addEventListener("input", () => {
    box.value = log2 ? 2 ** slider.value : slider.value;
    if (log2) slider.setAttribute("aria-valuetext", box.value);
  });
  box.addEventListener("change", () => {
    const min = Number(box.min);
    const max = Number(box.max);
    const value = Math.min(max, Math.max(min, Number(box.value) || min));
    box.value = value;
    slider.value = log2 ? Math.round(Math.log2(value)) : value;
    if (log2) slider.setAttribute("aria-valuetext", value);
  });

  const min = Number(slider.min);
  const max = Number(slider.max);
  const ticks = document.createElement("div");
  ticks.className = "ticks";
  ticks.setAttribute("aria-hidden", "true");
  for (const option of slider.list.options) {
    const value = Number(option.value);
    const span = document.createElement("span");
    span.textContent = option.label || option.value;
    const fraction = (value - min) / (max - min);
    // The thumb is about 16px wide, so its center runs from 8px to (width - 8px).
    span.style.left = `calc(8px + (100% - 16px) * ${fraction})`;
    if (value === min) span.className = "start";
    if (value === max) span.className = "end";
    ticks.append(span);
  }
  slider.after(ticks);
}

// The chosen images. They start as the examples and change when a file is picked.
const files = { source: null, target: null };
let engineReady = false;
let running = false;
let lastRun = null; // the settings of the run in progress

function updateGenerate() {
  generateButton.disabled = !engineReady || running || !files.source || !files.target;
}

function setFile(name, file) {
  const picker = form.elements[name].closest(".picker");
  const img = picker.querySelector("img");
  const caption = picker.querySelector(".picker-file");
  if (img.src) URL.revokeObjectURL(img.src);

  // Only keep the file once the browser has shown it, so non-images are refused here.
  files[name] = null;
  updateGenerate();
  caption.textContent = file.name;
  caption.classList.remove("error");
  img.onload = () => {
    files[name] = file;
    updateGenerate();
  };
  img.onerror = () => {
    img.removeAttribute("src");
    caption.textContent = "Not an image";
    caption.classList.add("error");
  };
  img.src = URL.createObjectURL(file);
}

for (const name of ["source", "target"]) {
  const input = form.elements[name];
  input.addEventListener("change", () => {
    if (input.files[0]) setFile(name, input.files[0]);
  });
}

for (const [name, url] of Object.entries(EXAMPLES)) {
  fetch(url)
    .then((response) => response.blob())
    .then((blob) => setFile(name, new File([blob], url.split("/").pop(), { type: blob.type })));
}

// Show only the settings that apply: data-mode marks settings for one mode,
// data-output="gif" those for a GIF (Frames, Motion, Reverse).
function showSettings() {
  const mode = form.elements.mode.value;
  const gif = form.elements.output.value === "gif";
  for (const el of form.querySelectorAll("[data-mode], [data-output]")) {
    const wrongMode = el.dataset.mode && el.dataset.mode !== mode;
    const wrongOutput = el.dataset.output && !gif;
    el.hidden = Boolean(wrongMode || wrongOutput);
  }
  // The image labels change with the mode, e.g. Target becomes Palette.
  for (const label of document.querySelectorAll(".caption-label[data-rearrange]")) {
    label.textContent = label.dataset[mode];
  }
}
for (const radio of [...form.elements.mode, ...form.elements.output]) {
  radio.addEventListener("change", showSettings);
}
showSettings();

// Read a number box, kept inside its min and max.
function readNumber(id) {
  const box = document.getElementById(`${id}-value`);
  const value = Number(box.value) || Number(box.min);
  return Math.min(Number(box.max), Math.max(Number(box.min), value));
}

// The keyword arguments for web.run. Settings that do not apply are ignored there.
function readSettings() {
  return {
    size: Math.round(readNumber("size")),
    lam: readNumber("lam"),
    interpolate: readNumber("interpolate"),
    animated: form.elements.output.value === "gif",
    n_frames: Math.round(readNumber("n_frames")),
    fluid: form.elements.motion.value === "fluid",
    scale: Math.round(readNumber("scale")),
    boomerang: form.elements.boomerang.checked,
  };
}

const worker = new Worker("./worker.js", { type: "module" });

worker.onmessage = ({ data }) => {
  if (data.type === "loading") {
    const stage = LOADING[data.stage];
    engineStatusEl.textContent = stage.label;
    engineFillEl.style.width = `${(stage.start + (stage.end - stage.start) * data.fraction) * 100}%`;
  } else if (data.type === "ready") {
    engineStatusEl.textContent = "Engine ready";
    engineStatusEl.className = "ready";
    engineFillEl.parentElement.hidden = true;
    engineReady = true;
    updateGenerate();
  } else if (data.type === "done") {
    URL.revokeObjectURL(gifEl.src);
    // web.run returns a GIF, or a PNG when only the final image was asked for.
    const type = lastRun.animated ? "image/gif" : "image/png";
    const url = URL.createObjectURL(new Blob([data.gif], { type }));
    downloadEl.download = lastRun.animated ? "pixelshift.gif" : "pixelshift.png";
    downloadEl.textContent = lastRun.animated ? "Download GIF" : "Download image";
    gifEl.alt = lastRun.animated ? "Animation of the pixels moving" : "The final image";
    gifEl.src = url;
    downloadEl.href = url;
    gifEl.hidden = false;
    timeEl.textContent = `Made in ${data.seconds.toFixed(1)} s`;
    progressEl.hidden = true;
    resultFootEl.hidden = false;
    running = false;
    updateGenerate();
  } else if (data.type === "error" && !engineReady) {
    // The engine failed before any run started.
    engineStatusEl.textContent = `Engine failed: ${data.message}`;
    engineStatusEl.className = "error";
  } else if (data.type === "error") {
    progressEl.hidden = false;
    running = false;
    if (data.fatal) {
      // Python crashed and cannot run again until the page reloads.
      engineReady = false;
      setStatus(`${data.message} Reload the page to continue.`, "error");
    } else {
      setStatus(data.message, "error");
    }
    updateGenerate();
  }
};

worker.onerror = (event) => {
  engineStatusEl.textContent = `Engine failed: ${event.message || "unknown error"}`;
  engineStatusEl.className = "error";
};

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  running = true;
  updateGenerate();
  resultFootEl.hidden = true;
  gifEl.hidden = true;
  emptyEl.hidden = true;
  progressEl.hidden = false;
  const mode = form.elements.mode.value;
  const settings = readSettings();
  lastRun = settings;
  setStatus(settings.animated ? "Making the GIF…" : "Making the image…");

  // Read the files fresh each run: the buffers are handed over to the worker.
  const [source, target] = await Promise.all([
    files.source.arrayBuffer(),
    files.target.arrayBuffer(),
  ]);
  worker.postMessage({ type: "run", mode, source, target, settings }, [
    source,
    target,
  ]);
});
