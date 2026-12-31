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
  const micropip = pyodide.pyimport("micropip");
  const wheel = new URL("pixelshift-0.1.0-py3-none-any.whl", import.meta.url);
  await micropip.install(wheel.href);
  pyodide.runPython("import pixelshift.web");

  postMessage({ type: "ready" });
} catch (error) {
  postMessage({ type: "error", message: error.message });
}
