"""Start the Windows inference engine with an already installed Ollama GGUF."""
import json
import os
from pathlib import Path
import subprocess
import time
import httpx

def launch(model="qwen3:8b"):
    root = Path(os.environ["LOCALAPPDATA"]) / "Programs/Ollama/lib/ollama"
    models = Path(os.getenv("OLLAMA_MODELS", Path.home()/".ollama/models"))
    name, tag = model.split(":")
    if not name.isalnum() or not tag.isalnum():
        raise ValueError("Nume de model invalid.")
    manifest = json.loads((models / "manifests/registry.ollama.ai/library" / name / tag).read_bytes())
    layer = next(x for x in manifest["layers"] if x["mediaType"] == "application/vnd.ollama.image.model")
    path = models / "blobs" / layer["digest"].replace(":", "-")
    env = os.environ.copy()
    if (root/"cuda_v13/ggml-cuda.dll").exists():
        env["GGML_BACKEND_PATH"] = str(root/"cuda_v13/ggml-cuda.dll")
        env["PATH"] = str(root/"cuda_v13") + ";" + env["PATH"]
    return subprocess.Popen([str(root/"llama-server.exe"), "-m", str(path), "--host","127.0.0.1",
        "--port","18479","-c","4096","-np","1","--no-ui","--no-slots","--reasoning","off",
        "--sleep-idle-seconds","120","-ngl","auto","--alias",model], env=env,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)

if __name__ == "__main__":
    proc = launch()
    print("Motor", proc.pid, flush=True)
    for _ in range(60):
        if proc.poll() is not None:
            raise RuntimeError(proc.returncode)
        try:
            if httpx.get("http://127.0.0.1:18479/health",timeout=1).is_success:
                print("Model activ", flush=True)
                break
        except httpx.HTTPError:
            pass
        time.sleep(1)
    proc.wait()
