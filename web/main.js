const statusEl = document.getElementById("status");
const resultEl = document.getElementById("result");

const LOADING_LABELS = {
  runtime: "Loading Python…",
  packages: "Loading libraries…",
  pixelshift: "Loading PixelShift…",
};

const worker = new Worker("./worker.js", { type: "module" });

worker.onmessage = ({ data }) => {
  if (data.type === "loading") {
    statusEl.textContent = LOADING_LABELS[data.stage];
  } else if (data.type === "ready") {
    statusEl.textContent = "Making the example GIF…";
  } else if (data.type === "done") {
    const blob = new Blob([data.gif], { type: "image/gif" });
    resultEl.src = URL.createObjectURL(blob);
    statusEl.textContent = `Done in ${data.seconds.toFixed(1)} s`;
  } else if (data.type === "error") {
    statusEl.textContent = `Error: ${data.message}`;
  }
};

worker.onerror = (event) => {
  statusEl.textContent = `Error: ${event.message || "the worker failed to load"}`;
};
