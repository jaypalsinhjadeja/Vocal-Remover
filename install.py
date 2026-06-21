import os
import sys
import shutil
import urllib.request
import zipfile
import subprocess
import shutil
from pathlib import Path

# Configuration
WORKSPACE_DIR = Path(__file__).parent.resolve()
BACKEND_DIR = WORKSPACE_DIR / "backend"
FRONTEND_DIR = WORKSPACE_DIR / "frontend"
BIN_DIR = BACKEND_DIR / "bin"
NODE_DIR = BIN_DIR / "node"
FFMPEG_DIR = BIN_DIR / "ffmpeg"

NODE_ZIP_URL = "https://nodejs.org/dist/v20.11.1/node-v20.11.1-win-x64.zip"
FFMPEG_ZIP_URL = "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip"

def log(msg: str):
    print(f"\n>>> [INSTALLER] {msg}", flush=True)

def check_gpu() -> bool:
    """Check if an NVIDIA GPU is available on the system."""
    try:
        output = subprocess.check_output(
            ["powershell", "-Command", "Get-CimInstance Win32_VideoController | Select-Object Name"],
            text=True
        )
        log("Detected Video Controllers:")
        print(output.strip())
        if "NVIDIA" in output.upper():
            log("NVIDIA GPU detected. GPU acceleration will be enabled.")
            return True
    except Exception as e:
        print(f"Error checking GPU: {e}")
    
    log("No NVIDIA GPU detected. Falling back to CPU-only mode.")
    return False

def check_command(cmd: str) -> bool:
    """Check if a command is available on system PATH."""
    return shutil.which(cmd) is not None

def download_file(url: str, dest_path: Path):
    """Download a file with a console progress bar."""
    log(f"Downloading {url} ...")
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    
    def report(block_num, block_size, total_size):
        read_so_far = block_num * block_size
        if total_size > 0:
            percent = min(100, (read_so_far * 100) // total_size)
            sys.stdout.write(f"\rDownloading... {percent}% ({read_so_far // (1024*1024)}MB / {total_size // (1024*1024)}MB)")
            sys.stdout.flush()
        else:
            sys.stdout.write(f"\rDownloading... {read_so_far // (1024*1024)}MB")
            sys.stdout.flush()
            
    urllib.request.urlretrieve(url, dest_path, reporthook=report)
    print("\nDownload complete!", flush=True)

def extract_zip(zip_path: Path, extract_to: Path):
    """Extract a ZIP archive to a folder."""
    log(f"Extracting {zip_path} to {extract_to} ...")
    extract_to.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
        zip_ref.extractall(extract_to)
    log("Extraction complete!")

def setup_ffmpeg():
    """Download and set up local FFmpeg if not present on system PATH."""
    if check_command("ffmpeg"):
        log("FFmpeg is already installed on system PATH. Skipping local installation.")
        return
    
    ffmpeg_exe = FFMPEG_DIR / "ffmpeg.exe"
    if ffmpeg_exe.exists():
        log("Local FFmpeg already present.")
        return

    log("FFmpeg not found. Setting up local FFmpeg...")
    zip_path = WORKSPACE_DIR / "temp_ffmpeg.zip"
    try:
        download_file(FFMPEG_ZIP_URL, zip_path)
        extract_to = WORKSPACE_DIR / "temp_ffmpeg_extract"
        extract_zip(zip_path, extract_to)
        
        # Find ffmpeg.exe and ffprobe.exe inside the extracted folder
        FFMPEG_DIR.mkdir(parents=True, exist_ok=True)
        for p in extract_to.rglob("ffmpeg.exe"):
            shutil.copy2(p, FFMPEG_DIR / "ffmpeg.exe")
        for p in extract_to.rglob("ffprobe.exe"):
            shutil.copy2(p, FFMPEG_DIR / "ffprobe.exe")
            
        log(f"Local FFmpeg successfully set up at {FFMPEG_DIR}")
        
        # Cleanup
        shutil.rmtree(extract_to, ignore_errors=True)
        zip_path.unlink(missing_ok=True)
    except Exception as e:
        log(f"Failed to set up local FFmpeg: {e}")
        sys.exit(1)

def setup_node():
    """Download and set up local Node.js if not present on system PATH."""
    if check_command("node") and check_command("npm"):
        log("Node.js and NPM are already installed on system PATH. Skipping local installation.")
        return
    
    node_exe = NODE_DIR / "node.exe"
    if node_exe.exists():
        log("Local Node.js already present.")
        return

    log("Node.js/NPM not found. Setting up local portable Node.js...")
    zip_path = WORKSPACE_DIR / "temp_node.zip"
    try:
        download_file(NODE_ZIP_URL, zip_path)
        extract_to = WORKSPACE_DIR / "temp_node_extract"
        extract_zip(zip_path, extract_to)
        
        # Find the root folder inside the zip and move it to NODE_DIR
        extracted_dirs = [d for d in extract_to.iterdir() if d.is_dir()]
        if extracted_dirs:
            shutil.move(str(extracted_dirs[0]), str(NODE_DIR))
            
        log(f"Local Node.js successfully set up at {NODE_DIR}")
        
        # Cleanup
        shutil.rmtree(extract_to, ignore_errors=True)
        zip_path.unlink(missing_ok=True)
    except Exception as e:
        log(f"Failed to set up local Node.js: {e}")
        sys.exit(1)

def setup_venv():
    """Create virtual environment and install backend requirements."""
    venv_dir = BACKEND_DIR / "venv"
    pip_path = venv_dir / "Scripts" / "pip.exe"
    python_path = venv_dir / "Scripts" / "python.exe"

    if not venv_dir.exists():
        log("Creating virtual environment...")
        subprocess.run([sys.executable, "-m", "venv", str(venv_dir)], check=True)
    else:
        log("Virtual environment already exists.")

    log("Upgrading pip...")
    subprocess.run([str(python_path), "-m", "pip", "install", "--upgrade", "pip"], check=True)

    # Detect GPU for PyTorch installation
    has_nvidia = check_gpu()
    
    log("Installing PyTorch and ONNX Runtime...")
    if has_nvidia:
        # GPU installation
        subprocess.run([
            str(pip_path), "install", 
            "torch", "torchaudio", 
            "--index-url", "https://download.pytorch.org/whl/cu121"
        ], check=True)
        subprocess.run([str(pip_path), "install", "onnxruntime-gpu"], check=True)
    else:
        # CPU installation
        subprocess.run([
            str(pip_path), "install", 
            "torch", "torchaudio", 
            "--index-url", "https://download.pytorch.org/whl/cpu"
        ], check=True)
        subprocess.run([str(pip_path), "install", "onnxruntime"], check=True)

    log("Installing remaining backend packages from requirements.txt...")
    req_file = BACKEND_DIR / "requirements.txt"
    subprocess.run([str(pip_path), "install", "-r", str(req_file)], check=True)
    log("Backend packages installed successfully.")

def build_frontend():
    """Compile Next.js frontend and copy static files to backend."""
    log("Building frontend...")
    
    # Configure PATH to include local node/npm and ffmpeg
    env = os.environ.copy()
    paths = []
    
    if FFMPEG_DIR.exists():
        paths.append(str(FFMPEG_DIR))
    if NODE_DIR.exists():
        paths.append(str(NODE_DIR))
        
    if paths:
        env["PATH"] = ";".join(paths) + ";" + env.get("PATH", "")

    # Define npm command (on Windows, portable node zip uses npm.cmd)
    npm_cmd = "npm"
    if NODE_DIR.exists():
        npm_cmd = str(NODE_DIR / "npm.cmd")

    log("Running 'npm install' in frontend directory...")
    subprocess.run([npm_cmd, "install"], cwd=str(FRONTEND_DIR), env=env, shell=True, check=True)

    log("Running 'npm run build' in frontend directory...")
    subprocess.run([npm_cmd, "run", "build"], cwd=str(FRONTEND_DIR), env=env, shell=True, check=True)

    # Next.js export outputs to frontend/out by default if next.config.js is configured for export
    out_dir = FRONTEND_DIR / "out"
    static_dir = BACKEND_DIR / "static"
    
    if not out_dir.exists():
        log(f"Error: Next.js export directory {out_dir} not found. Check if output is set to 'export' in next.config.js.")
        sys.exit(1)
        
    log(f"Copying frontend build files to {static_dir} ...")
    if static_dir.exists():
        shutil.rmtree(static_dir)
    shutil.copytree(out_dir, static_dir)
    log("Frontend integrated successfully.")

def main():
    log("Starting installation process...")
    
    # 1. Setup local binaries if needed
    setup_ffmpeg()
    setup_node()
    
    # 2. Setup python backend virtualenv and packages
    setup_venv()
    
    # 3. Setup and build frontend
    build_frontend()
    
    log("INSTALLATION COMPLETED SUCCESSFULLY!")
    log("Double-click start_app.bat to launch the application.")

if __name__ == "__main__":
    main()
