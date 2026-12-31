import { loadPyodide } from "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/pyodide.mjs";

const show = (message) => postMessage({ type: "status", message });

try {
  show("Loading Python...");
  const pyodide = await loadPyodide();

  const packages = { numpy: "NumPy", scipy: "SciPy", pillow: "Pillow", micropip: "micropip" };
  for (const [name, label] of Object.entries(packages)) {
    show(`Loading ${label}...`);
    await pyodide.loadPackage(name);
  }

  show("Loading Pixelshift...");
  const fetchBytes = async (url) => {
    const response = await fetch(url);
    if (!response.ok) throw new Error(`Could not load ${url}`);
    return new Uint8Array(await response.arrayBuffer());
  };

  const micropip = pyodide.pyimport("micropip");
  const wheel = new URL("pixelshift-0.1.0-py3-none-any.whl", import.meta.url);
  await micropip.install(wheel.href);
  const web = pyodide.pyimport("pixelshift.web");
  postMessage({ type: "ready" });

  const source = await fetchBytes("lion.png");
  const target = await fetchBytes("space.png");
  const toBytes = pyodide.globals.get("bytes");

  show("Making the GIF...");
  const start = performance.now();
  const result = web.run.callKwargs(toBytes(source), toBytes(target), {
    mode: "rearrange",
    size: 48,
    n_frames: 30,
  });
  const gif = result.toJs();
  result.destroy();
  const seconds = (performance.now() - start) / 1000;

  postMessage({ type: "gif", gif, seconds });

} catch (error) {
  postMessage({ type: "error", message: error.message });
}
