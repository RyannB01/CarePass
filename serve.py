"""Launch an optional private Qwen worker alongside the local demo."""
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import time
import urllib.request
import uvicorn

def launch():
    ollama=shutil.which("ollama")
    runner=os.environ.get("CAREPASS_LLAMA_SERVER") or shutil.which("llama-server")
    if not runner and ollama:
        runner=Path(ollama).parent/"lib"/"ollama"/"llama-server.exe"
    if not runner or not Path(runner).is_file():
        return None
    model=os.environ.get("CAREPASS_QWEN_GGUF")
    if not model:
        root=Path(os.environ.get("OLLAMA_MODELS",Path.home()/".ollama"/"models"))
        manifest=root/"manifests"/"registry.ollama.ai"/"library"/"qwen2.5"/"3b"
        if not manifest.is_file():
            return None
        layers=json.loads(manifest.read_text())["layers"]
        digest=next(v["digest"] for v in layers if v["mediaType"].endswith(".model"))
        model=root/"blobs"/digest.replace(":","-")
    if not Path(model).is_file():
        return None
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
    key=secrets.token_urlsafe()
    process=subprocess.Popen([str(runner),"-m",str(model),"--host","127.0.0.1","--port",str(port),
        "--no-webui","--api-key",key,"-np","1","-c","2048","-t","4","-ngl","0"],
        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    for _ in range(100):
        if process.poll() is not None:
            return None
        try:
            req=urllib.request.Request(f"http://127.0.0.1:{port}/health",headers={"Authorization":"Bearer "+key})
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=.4) as res:
                if json.load(res).get("status")=="ok":
                    os.environ.update(CAREPASS_PORT=str(port),CAREPASS_TOKEN=key)
                    return process
        except (OSError,ValueError):
            pass
        time.sleep(.15)
    process.terminate()
    return None

if __name__=="__main__":
    worker=None
    try:
        try:
            worker=launch()
        except (OSError,ValueError,KeyError,StopIteration):
            pass
        print("Local Qwen ready" if worker else "Using source lookup only",flush=True)
        uvicorn.run("main:app",host="127.0.0.1",port=8765)
    finally:
        if worker:
            worker.terminate()
            worker.wait()
