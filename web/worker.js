import { loadPyodide } from "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/pyodide.mjs";

const WHEEL = "pixelshift-0.1.0-py3-none-any.whl";
const PACKAGES = ["numpy", "scipy", "pillow", "micropip"];

const loading = (stage, fraction) => postMessage({ type: "loading", stage, fraction });

// Keep the last line of a Python traceback, which says what went wrong.
function shortMessage(error) {
  const lines = String(error.message || error).trim().split("\n");
  return lines[lines.length - 1];
}

async function fetchBytes(url) {
  const response = await fetch(new URL(url, import.meta.url));
  if (!response.ok) throw new Error(`Could not load ${url}`);
  return new Uint8Array(await response.arrayBuffer());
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
  await micropip.install(new URL(WHEEL, import.meta.url).href);
  const web = pyodide.pyimport("pixelshift.web");
  loading("pixelshift", 1);

  return { pyodide, web };
}

// Turn two images into GIF bytes. kwargs are passed to web.run as keyword arguments.
function makeGif({ pyodide, web }, source, target, kwargs) {
  const toBytes = pyodide.globals.get("bytes");
  const result = web.run.callKwargs(toBytes(source), toBytes(target), kwargs);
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
    postMessage({ type: "error", message: shortMessage(error) });
  },
);

// Set right away so that no message is lost while the engine loads.
self.onmessage = async ({ data }) => {
  if (data.type !== "run") return;
  try {
    const engine = await enginePromise;
    // Hard-coded example run, until the page sends the chosen images.
    const source = await fetchBytes("examples/flamingo.png");
    const target = await fetchBytes("examples/panther.png");
    const start = performance.now();
    const gif = makeGif(engine, source, target, { mode: "rearrange", size: 48, n_frames: 30 });
    const seconds = (performance.now() - start) / 1000;
    postMessage({ type: "done", gif: gif.buffer, seconds }, [gif.buffer]);
  } catch (error) {
    console.error(error);
    postMessage({ type: "error", message: shortMessage(error) });
  }
};
