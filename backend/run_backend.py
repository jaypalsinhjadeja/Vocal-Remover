import uvicorn
import webbrowser
import time
import threading
import socket
import sys
from pathlib import Path

def is_server_alive(host: str, port: int) -> bool:
    """Check if a port is open."""
    try:
        with socket.create_connection((host, port), timeout=1.0):
            return True
    except OSError:
        return False

def open_browser_when_ready(host: str, port: int):
    """Wait for the server to boot and open the browser."""
    print(">>> [LAUNCHER] Waiting for server to start...", flush=True)
    # Poll for up to 15 seconds
    for _ in range(30):
        if is_server_alive(host, port):
            url = f"http://localhost:{port}"
            print(f">>> [LAUNCHER] Server is online! Opening browser at {url}", flush=True)
            webbrowser.open(url)
            return
        time.sleep(0.5)
    print(">>> [WARNING] Server start timeout. Browser not opened automatically.", flush=True)

if __name__ == "__main__":
    # Ensure current directory is in sys.path
    sys.path.append(str(Path(__file__).parent.resolve()))
    
    host = "127.0.0.1"
    port = 8000
    
    # Start browser opener thread
    threading.Thread(target=open_browser_when_ready, args=(host, port), daemon=True).start()
    
    # Start Uvicorn FastAPI server
    uvicorn.run("app.main:app", host=host, port=port, log_level="info")
