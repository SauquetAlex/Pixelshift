const form = document.getElementById("form");
const generateButton = document.getElementById("generate");
const statusEl = document.getElementById("status");
const progressEl = document.getElementById("progress");
const stagesEl = document.getElementById("stages");
const elapsedEl = document.getElementById("elapsed");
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

// Label of each phase, in order. Python does not report "prepare": it ends
// when the first transport update arrives.
const STAGES = {
  rearrange: {
    prepare: "Loading images",
    transport: "Sliced optimal transport",
    match: "Nearest-neighbor matching",
    frames: "Rendering Voronoi frames",
    encode: "Encoding GIF",
  },
  recolor: {
    prepare: "Loading images",
    transport: "Sliced optimal transport",
    frames: "Blending colors",
    encode: "Encoding GIF",
  },
};

// The examples shown when the page opens.
const START = { source: "examples/flamingo.png", target: "examples/panther.png" };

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
let lastRun = null; // the mode and settings of the run in progress
let runStart = 0;
let clock = null; // updates the elapsed time every second

function showElapsed() {
  elapsedEl.textContent = `${Math.floor((performance.now() - runStart) / 1000)} s`;
}

function stopClock() {
  clearInterval(clock);
  clock = null;
}

// The phases of the current run, one row each. Only one phase runs at a time:
// the ones before it are done, the ones after it are waiting.
let phases = []; // { key, row, fill, value, fraction, start }
let current = 0;

function buildPhases(mode, animated) {
  // An image has no frames to draw or GIF to encode.
  const keys = Object.keys(STAGES[mode]).filter(
    (key) => animated || (key !== "frames" && key !== "encode"),
  );
  phases = keys.map((key) => {
    const row = document.createElement("li");
    row.className = "stage";
    row.dataset.state = "pending";
    row.innerHTML = `
      <div class="stage-head">
        <span class="stage-mark"></span>
        <span class="stage-label"></span>
        <span class="stage-value"></span>
      </div>
      <div class="bar"><div class="fill"></div></div>`;
    row.querySelector(".stage-label").textContent = STAGES[mode][key];
    return {
      key,
      row,
      fill: row.querySelector(".fill"),
      value: row.querySelector(".stage-value"),
      fraction: 0,
      start: 0,
    };
  });
  stagesEl.replaceChildren(...phases.map((phase) => phase.row));
  current = -1;
  startPhase(0);
}

function setFraction(phase, fraction) {
  phase.fraction = Math.max(phase.fraction, fraction); // never backwards
  phase.row.classList.toggle("waiting", phase.fraction === 0);
  phase.fill.style.width = phase.fraction === 0 ? "" : `${phase.fraction * 100}%`;
  phase.value.textContent = phase.fraction === 0 ? "" : `${Math.floor(phase.fraction * 100)}%`;
}

function finishPhase(phase) {
  phase.row.classList.remove("waiting");
  phase.row.dataset.state = "done";
  phase.fill.style.width = "100%";
  phase.value.textContent = `${((performance.now() - phase.start) / 1000).toFixed(1)} s`;
}

// Finish every phase before index, then run the one at index (if any).
function startPhase(index) {
  for (let i = Math.max(current, 0); i < Math.min(index, phases.length); i++) {
    finishPhase(phases[i]);
  }
  current = index;
  if (index >= phases.length) return;
  const phase = phases[index];
  phase.row.dataset.state = "current";
  phase.start = performance.now();
  setFraction(phase, 0);
}

function onProgress(stage, fraction) {
  const index = phases.findIndex((phase) => phase.key === stage);
  if (index < current) return; // unknown or already finished
  if (index > current) startPhase(index);
  setFraction(phases[index], fraction);
  // The next phase starts as soon as this one ends, even before it reports.
  if (fraction >= 1) startPhase(index + 1);
}

// During a run the button cancels it; otherwise it needs the engine and two images.
function updateGenerate() {
  generateButton.textContent = running ? "Cancel" : "Generate";
  generateButton.classList.toggle("secondary", running);
  generateButton.disabled = !running && (!engineReady || !files.source || !files.target);
}

async function useExample(name, url) {
  const blob = await fetch(url).then((response) => response.blob());
  setFile(name, new File([blob], url.split("/").pop(), { type: blob.type }));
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

for (const [name, url] of Object.entries(START)) useExample(name, url);

// Drag and drop: an example, or an image file from the computer, dropped on a
// tile replaces that image.
const EXAMPLE_TYPE = "application/x-pixelshift-example";
for (const example of document.querySelectorAll(".example")) {
  example.addEventListener("dragstart", (event) => {
    event.dataTransfer.setData(EXAMPLE_TYPE, example.dataset.src);
    event.dataTransfer.effectAllowed = "copy";
  });
}
for (const name of ["source", "target"]) {
  const picker = form.elements[name].closest(".picker");
  const accepts = (event) =>
    event.dataTransfer.types.includes(EXAMPLE_TYPE) || event.dataTransfer.types.includes("Files");
  picker.addEventListener("dragover", (event) => {
    if (!accepts(event)) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = "copy";
    picker.classList.add("drop");
  });
  picker.addEventListener("dragleave", () => picker.classList.remove("drop"));
  picker.addEventListener("drop", (event) => {
    event.preventDefault();
    picker.classList.remove("drop");
    const example = event.dataTransfer.getData(EXAMPLE_TYPE);
    if (example) useExample(name, example);
    else if (event.dataTransfer.files[0]) setFile(name, event.dataTransfer.files[0]);
  });
}

// Show only the settings that apply: data-mode marks settings for one mode,
// data-output="gif" those for a GIF (Frames, Scale, Motion, Boomerang).
function showSettings() {
  const mode = form.elements.mode.value;
  const gif = form.elements.output.value === "gif";
  for (const el of form.querySelectorAll("[data-mode], [data-output]")) {
    const wrongMode = el.dataset.mode && el.dataset.mode !== mode;
    const wrongOutput = el.dataset.output && !gif;
    el.hidden = Boolean(wrongMode || wrongOutput);
  }
  // The image labels change with the mode, e.g. Target becomes Palette.
  for (const label of document.querySelectorAll("[data-rearrange]")) {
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

let worker = null;

// Start a worker, which loads the engine again. Used on page load and after Cancel.
function startWorker() {
  engineReady = false;
  engineStatusEl.textContent = LOADING.runtime.label;
  engineStatusEl.className = "";
  engineFillEl.style.width = "0";
  engineFillEl.parentElement.hidden = false;
  worker = new Worker("./worker.js", { type: "module" });
  worker.onmessage = onWorkerMessage;
  worker.onerror = onWorkerCrash;
  updateGenerate();
}

// A run ended without a result: show the message, mark the phase it stopped in.
function endRunWithError(message, state = "failed") {
  stopClock();
  running = false;
  progressEl.hidden = false;
  if (phases[current]) {
    phases[current].row.classList.remove("waiting");
    phases[current].row.dataset.state = state;
  }
  setStatus(message, state === "failed" ? "error" : "");
  updateGenerate();
}

function onWorkerMessage({ data }) {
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
  } else if (data.type === "progress") {
    onProgress(data.stage, data.fraction);
  } else if (data.type === "done") {
    stopClock();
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
  } else if (data.type === "error" && !running) {
    // The engine failed before any run started.
    engineStatusEl.textContent = `Engine failed: ${data.message}`;
    engineStatusEl.className = "error";
  } else if (data.type === "error" && data.fatal) {
    // Python crashed and cannot run again: start a fresh worker.
    endRunWithError(`${data.message} Restarting the engine…`);
    worker.terminate();
    startWorker();
  } else if (data.type === "error") {
    endRunWithError(data.message);
  }
}

// The worker itself failed (not a Python error): while loading or during a run.
function onWorkerCrash(event) {
  console.error("Worker error:", event.message, `${event.filename}:${event.lineno}`);
  if (running) {
    endRunWithError("The engine stopped unexpectedly. Restarting it…");
    worker.terminate();
    startWorker();
  } else {
    engineStatusEl.textContent = "Engine failed to load. Reload the page to try again.";
    engineStatusEl.className = "error";
  }
}

// Cancel: stop the worker (Python cannot be interrupted) and start a fresh one.
// The images and settings stay as they are.
function cancelRun() {
  worker.terminate();
  endRunWithError("Cancelled.", "cancelled");
  startWorker();
}

startWorker();

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (running) {
    cancelRun();
    return;
  }
  running = true;
  updateGenerate();
  resultFootEl.hidden = true;
  gifEl.hidden = true;
  emptyEl.hidden = true;
  progressEl.hidden = false;
  const mode = form.elements.mode.value;
  const settings = readSettings();
  lastRun = { mode, ...settings };
  setStatus("");
  buildPhases(mode, settings.animated);
  runStart = performance.now();
  showElapsed();
  clock = setInterval(showElapsed, 1000);

  // Read the files fresh each run: the buffers are handed over to the worker.
  const [source, target] = await Promise.all([
    files.source.arrayBuffer(),
    files.target.arrayBuffer(),
  ]);
  if (!running) return; // cancelled while the files were being read
  worker.postMessage({ type: "run", mode, source, target, settings }, [
    source,
    target,
  ]);
});
