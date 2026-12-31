const statusEl = document.getElementById("status");
const worker = new Worker("worker.js", { type: "module" });

worker.onmessage = (event) => {
  const data = event.data;
  if (data.type === "status") statusEl.textContent = data.message;
  if (data.type === "ready") statusEl.textContent = "ready";
  if (data.type === "error") {
    statusEl.textContent = `Error: ${data.message}`;
    console.error(data.message);
  }
};


worker.onerror = (event) => {
  statusEl.textContent = `Error: ${event.message || "worker failed to load"}`;
};
