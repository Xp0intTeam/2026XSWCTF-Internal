(() => {
  "use strict";

  const MAX_INPUT = 256;

  const form = document.getElementById("check-form");
  const input = document.getElementById("flag-input");
  const button = document.getElementById("check-button");
  const status = document.getElementById("status");
  const encoder = new TextEncoder();

  let modulePromise = null;
  let busy = false;

  function setStatus(text, kind = "") {
    status.textContent = text;
    status.className = kind;
  }

  function readEmbeddedWasm() {
    const node = document.getElementById("wasm-data");
    if (!node) return null;
    const encoded = node.textContent.trim();
    if (!encoded) return null;

    const binary = atob(encoded);
    const bytes = new Uint8Array(binary.length);
    for (let i = 0; i < binary.length; i += 1) {
      bytes[i] = binary.charCodeAt(i);
    }
    return bytes;
  }

  function exposeArtifact(bytes) {
    const link = document.querySelector(".artifact-link");
    if (!link) return;
    link.href = URL.createObjectURL(new Blob([bytes], { type: "application/wasm" }));
  }

  async function loadModule() {
    let bytes = readEmbeddedWasm();
    const embedded = bytes !== null;
    if (!embedded) {
      const response = await fetch("challenge.wasm");
      if (!response.ok) {
        throw new Error(`challenge.wasm returned HTTP ${response.status}`);
      }
      bytes = new Uint8Array(await response.arrayBuffer());
    }

    const { instance } = await WebAssembly.instantiate(bytes, {});
    if (embedded) exposeArtifact(bytes);
    return instance;
  }

  function getModule() {
    if (!modulePromise) {
      modulePromise = loadModule().catch((error) => {
        modulePromise = null;
        throw error;
      });
    }
    return modulePromise;
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (busy) return;

    const candidate = encoder.encode(input.value);
    if (candidate.length === 0) {
      setStatus("Enter a flag.", "error");
      return;
    }
    if (candidate.length > MAX_INPUT) {
      setStatus("Input too large.", "error");
      return;
    }

    busy = true;
    button.disabled = true;
    setStatus("Checking...");

    try {
      const instance = await getModule();
      const { memory, input_ptr: inputPtr, check } = instance.exports;
      const pointer = inputPtr();
      new Uint8Array(memory.buffer, pointer, candidate.length).set(candidate);
      const accepted = check(candidate.length) === 1;
      setStatus(accepted ? "Correct flag." : "Wrong flag.", accepted ? "ok" : "bad");
    } catch (error) {
      setStatus(`Error: ${error instanceof Error ? error.message : String(error)}`, "error");
    } finally {
      busy = false;
      button.disabled = false;
    }
  });

  input.addEventListener("input", () => {
    if (status.className) setStatus("Ready.");
  });

  getModule().catch(() => {});
})();
