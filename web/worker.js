import { loadPyodide } from "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/pyodide.mjs";

import { BUILD, WHEEL } from "./version.js";

const PACKAGES = ["numpy", "scipy", "pillow", "micropip"];

const loading = (stage, fraction) => postMessage({ type: "loading", stage, fraction });

// The last line of a Python traceback says what went wrong, e.g.
// "ValueError: image must be RGB". Keep that, without the error's class name.
function lastLine(error) {
  const lines = String(error.message || error).trim().split("\n");
  return lines[lines.length - 1];
}

function shortMessage(error) {
  const last = lastLine(error);
  if (/UnidentifiedImageError|cannot identify image file/.test(last)) {
    return "One of the images could not be read. Try a PNG or JPEG.";
  }
  const text = last.replace(/^[\w.]+(Error|Exception): /, "");
  return `Something went wrong: ${text.charAt(0).toLowerCase()}${text.slice(1)}`;
}

// How Python reports running out of the browser's memory (at most 4 GB).
const OUT_OF_MEMORY =
  /MemoryError|array is too big|Maximum allowed dimension exceeded|Array buffer allocation failed|out of memory/i;

// An error message for the page. After a fatal error Python cannot run again.
function describeError(error) {
  const fatal = Boolean(error?.pyodide_fatal_error);
  if (fatal || OUT_OF_MEMORY.test(String(error?.message || error))) {
    return {
      type: "error",
      message: "Ran out of memory. Try a smaller size or scale.",
      fatal,
    };
  }
  return { type: "error", message: shortMessage(error), fatal: false };
}

async function loadEngine() {
  loading("runtime", 0);
  const pyodide = await loadPyodide();
  loading("runtime", 1);

  for (const [i, name] of PACKAGES.entries()) {
    loading("packages", i / PACKAGES.length);
    await pyodide.loadPackage(name);
  }
  loading("packages", 1);

  loading("pixelshift", 0);
  const micropip = pyodide.pyimport("micropip");
  // The build hash in the URL makes browsers fetch each new wheel, not a cached one.
  await micropip.install(new URL(`${WHEEL}?v=${BUILD}`, import.meta.url).href);
  const web = pyodide.pyimport("pixelshift.web");
  loading("pixelshift", 1);

  return { pyodide, web };
}

// The stage names Python reports, and the keys the page uses for them.
const STAGES = { Transport: "transport", Matching: "match", Rendering: "frames", Saving: "encode" };
const THROTTLE_MS = 50;

// Build the progress(stage, fraction) callback for one run. It posts each
// stage's own fraction, at most every 50 ms, but always when a stage starts
// or ends so the page never misses a change of phase.
function progressReporter() {
  let lastPost = 0;
  let lastStage = null;
  return (name, fraction) => {
    const stage = STAGES[name];
    if (!stage) return;
    const now = performance.now();
    const changed = stage !== lastStage;
    if (!changed && fraction < 1 && now - lastPost < THROTTLE_MS) return;
    lastPost = now;
    lastStage = stage;
    postMessage({ type: "progress", stage, fraction });
  };
}

// Turn two image files (ArrayBuffers) into GIF (or PNG) bytes.
// kwargs are passed to web.run as keyword arguments.
function makeGif({ pyodide, web }, source, target, kwargs) {
  const toBytes = pyodide.globals.get("bytes");
  const sourceBytes = toBytes(new Uint8Array(source));
  const targetBytes = toBytes(new Uint8Array(target));
  const progress = progressReporter();
  const result = web.run.callKwargs(sourceBytes, targetBytes, { ...kwargs, progress });
  sourceBytes.destroy();
  targetBytes.destroy();
  const gif = result.toJs();
  result.destroy();
  toBytes.destroy();
  return gif;
}

const enginePromise = loadEngine();
enginePromise.then(
  () => postMessage({ type: "ready" }),
  (error) => {
    console.error(error);
    postMessage({ type: "error", message: lastLine(error) });
  },
);

// Set right away so that no message is lost while the engine loads.
self.onmessage = async ({ data }) => {
  if (data.type !== "run") return;
  try {
    const engine = await enginePromise;
    const start = performance.now();
    const kwargs = { mode: data.mode, ...data.settings };
    const gif = makeGif(engine, data.source, data.target, kwargs);
    const seconds = (performance.now() - start) / 1000;
    postMessage({ type: "done", gif: gif.buffer, seconds }, [gif.buffer]);
  } catch (error) {
    console.error(error);
    postMessage(describeError(error));
  }
};
