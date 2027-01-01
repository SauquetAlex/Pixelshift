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

// Show the example images in the pickers. Uploads are wired in task 4.
for (const [name, url] of Object.entries(EXAMPLES)) {
  const picker = form.elements[name].closest(".picker");
  picker.querySelector("img").src = url;
  picker.querySelector(".picker-file").textContent = url.split("/").pop();
}

// Frames, Motion and Reverse only apply to a GIF.
function showOutputSettings() {
  const gif = form.elements.output.value === "gif";
  for (const el of form.querySelectorAll('[data-output="gif"]')) el.hidden = !gif;
  form.classList.toggle("short", !gif);
}
for (const radio of form.elements.output) radio.addEventListener("change", showOutputSettings);
showOutputSettings();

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
    generateButton.disabled = false;
  } else if (data.type === "done") {
    URL.revokeObjectURL(gifEl.src);
    const url = URL.createObjectURL(new Blob([data.gif], { type: "image/gif" }));
    gifEl.src = url;
    downloadEl.href = url;
    gifEl.hidden = false;
    timeEl.textContent = `Made in ${data.seconds.toFixed(1)} s`;
    progressEl.hidden = true;
    resultFootEl.hidden = false;
    generateButton.disabled = false;
  } else if (data.type === "error" && generateButton.disabled && progressEl.hidden) {
    // The engine failed before any run started.
    engineStatusEl.textContent = `Engine failed: ${data.message}`;
    engineStatusEl.className = "error";
  } else if (data.type === "error") {
    progressEl.hidden = false;
    setStatus(`Error: ${data.message}`, "error");
    generateButton.disabled = false;
  }
};

worker.onerror = (event) => {
  engineStatusEl.textContent = `Engine failed: ${event.message || "unknown error"}`;
  engineStatusEl.className = "error";
};

// For now Generate runs the hard-coded example; the inputs are not sent yet.
form.addEventListener("submit", (event) => {
  event.preventDefault();
  generateButton.disabled = true;
  resultFootEl.hidden = true;
  gifEl.hidden = true;
  emptyEl.hidden = true;
  progressEl.hidden = false;
  setStatus("Making the example GIF…");
  worker.postMessage({ type: "run" });
});
