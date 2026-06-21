import os
import sys
import threading
from pathlib import Path
from typing import Dict, Any, List

from app.config import config_manager
from app.utils.logging import log_info, log_error, log_warning

# Model requirements definition
# min_size: minimum byte size to consider the file valid (large weights vs small configs)
REQUIRED_MODELS = [
    {
        "name": "BS-RoFormer (Vocals/Phase)",
        "quality": "high / max",
        "files": [
            {
                "filename": "model_bs_roformer_ep_317_sdr_12.9755.ckpt",
                "url": "https://huggingface.co/Eddycrack864/Music-Source-Separation-Training/resolve/main/model_bs_roformer_ep_317_sdr_12.9755.ckpt",
                "min_size": 1024  # ~639MB weight file, must be > 1KB
            },
            {
                "filename": "model_bs_roformer_ep_317_sdr_12.9755.yaml",
                "url": "https://huggingface.co/Eddycrack864/Music-Source-Separation-Training/resolve/main/model_bs_roformer_ep_317_sdr_12.9755.yaml",
                "min_size": 50  # ~2KB config file
            }
        ],
        "download_source": "Hugging Face (Eddycrack864/Music-Source-Separation-Training)"
    },
    {
        "name": "MDX-Net (Vocals/Acoustics)",
        "quality": "all modes",
        "files": [
            {
                "filename": "UVR-MDX-NET-Voc_FT.onnx",
                "url": "https://huggingface.co/Anjok/model-repo/resolve/main/UVR-MDX-NET-Voc_FT.onnx",
                "min_size": 1024  # ~67MB ONNX model
            }
        ],
        "download_source": "Hugging Face (Anjok/model-repo)"
    },
    {
        "name": "HT-Demucs v4 (Vocals/Robustness)",
        "quality": "max",
        "files": [
            {
                "filename": "htdemucs_ft.yaml",
                "url": "https://github.com/TRvlvr/model_repo/releases/download/all_public_uvr_models/htdemucs_ft.yaml",
                "min_size": 50  # ~149 byte config, references torch.hub model hashes
            }
        ],
        "download_source": "GitHub (TRvlvr/model_repo)"
    }
]

# Thread safety lock for background downloads
DOWNLOAD_LOCK = threading.Lock()
IS_DOWNLOADING = False
DOWNLOAD_PROGRESS = ""

def get_models_report() -> Dict[str, Any]:
    """Check the existence of all model files and return a status report."""
    models_dir = config_manager.get_models_path()
    models_dir.mkdir(parents=True, exist_ok=True)
    
    report_models = []
    all_present = True
    
    for item in REQUIRED_MODELS:
        files_status = []
        item_present = True
        
        for f in item["files"]:
            file_path = models_dir / f["filename"]
            min_size = f.get("min_size", 50)  # use per-file minimum size threshold
            exists = file_path.exists() and file_path.stat().st_size > min_size
            files_status.append({
                "filename": f["filename"],
                "exists": exists,
                "url": f["url"]
            })
            if not exists:
                item_present = False
                all_present = False
                
        report_models.append({
            "name": item["name"],
            "quality": item["quality"],
            "files": files_status,
            "present": item_present,
            "download_source": item["download_source"]
        })
        
    global IS_DOWNLOADING, DOWNLOAD_PROGRESS
    return {
        "models_dir": str(models_dir.resolve()),
        "models": report_models,
        "all_present": all_present,
        "is_downloading": IS_DOWNLOADING,
        "download_progress": DOWNLOAD_PROGRESS
    }

def get_missing_files_for_quality(quality: str) -> List[Dict[str, Any]]:
    """Determine the list of missing model files required for a specific quality mode."""
    models_dir = config_manager.get_models_path()
    missing = []
    
    # Map quality mode to required model groups
    # Fast: MDX-Net only | High: RoFormer only | Max: RoFormer + MDX-Net
    needed_groups = []
    if quality.lower() == "fast":
        needed_groups = ["MDX-Net (Vocals/Acoustics)"]
    elif quality.lower() == "high":
        needed_groups = ["BS-RoFormer (Vocals/Phase)"]
    elif quality.lower() == "max":
        needed_groups = ["BS-RoFormer (Vocals/Phase)", "MDX-Net (Vocals/Acoustics)"]
    else:
        needed_groups = ["MDX-Net (Vocals/Acoustics)"]  # default to fast
        
    for item in REQUIRED_MODELS:
        if item["name"] in needed_groups:
            for f in item["files"]:
                file_path = models_dir / f["filename"]
                min_size = f.get("min_size", 50)
                if not file_path.exists() or file_path.stat().st_size <= min_size:
                    missing.append(f)
                    
    return missing

def download_file(url: str, dest_path: Path, filename: str, progress_callback=None, max_retries: int = 3):
    """Download a file using requests (with redirect support) or huggingface_hub for HF URLs.
    Includes retry logic for intermittent network failures."""
    
    # For HuggingFace URLs, try huggingface_hub first (handles auth + CDN properly)
    if "huggingface.co" in url:
        try:
            from huggingface_hub import hf_hub_download
            # Parse repo_id and filename from URL
            # URL format: https://huggingface.co/{repo_id}/resolve/main/{filename}
            parts = url.split("huggingface.co/")[1].split("/resolve/main/")
            if len(parts) == 2:
                repo_id = parts[0]
                hf_filename = parts[1]
                log_info(f"Downloading {filename} via huggingface_hub from {repo_id}...")
                downloaded_path = hf_hub_download(
                    repo_id=repo_id,
                    filename=hf_filename,
                    local_dir=str(dest_path.parent),
                    local_dir_use_symlinks=False
                )
                # hf_hub_download may place the file in a subdirectory; move it
                dl_path = Path(downloaded_path)
                if dl_path.resolve() != dest_path.resolve():
                    import shutil
                    shutil.move(str(dl_path), str(dest_path))
                log_info(f"Successfully downloaded {filename} via huggingface_hub.")
                return
        except Exception as e:
            log_warning(f"huggingface_hub download failed for {filename}: {e}. Falling back to requests...")
    
    # Fallback: use requests with proper session, redirect handling, and retries
    import requests
    import time as _time
    
    last_error = None
    for attempt in range(1, max_retries + 1):
        temp_dest = dest_path.with_suffix(".download")
        try:
            session = requests.Session()
            session.headers.update({
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            })
            
            # Use tuple timeout: (connect_timeout, read_timeout)
            response = session.get(url, stream=True, allow_redirects=True, timeout=(30, 300))
            response.raise_for_status()
            
            total_size = int(response.headers.get('content-length', 0))
            read_bytes = 0
            block_size = 1024 * 1024  # 1MB
            
            with open(temp_dest, "wb") as out_file:
                for chunk in response.iter_content(chunk_size=block_size):
                    if chunk:
                        out_file.write(chunk)
                        read_bytes += len(chunk)
                        
                        if progress_callback:
                            progress_callback(read_bytes, total_size)
                        
            if dest_path.exists():
                dest_path.unlink()
            temp_dest.rename(dest_path)
            return  # Success
            
        except Exception as e:
            last_error = e
            if temp_dest.exists():
                try:
                    temp_dest.unlink()
                except Exception:
                    pass
            
            if attempt < max_retries:
                wait_secs = 5 * attempt  # 5s, 10s, 15s backoff
                log_warning(f"Download attempt {attempt}/{max_retries} failed for {filename}: {e}. Retrying in {wait_secs}s...")
                _time.sleep(wait_secs)
            else:
                log_error(f"All {max_retries} download attempts failed for {filename}.")
                raise last_error

def _download_worker():
    global IS_DOWNLOADING, DOWNLOAD_PROGRESS
    
    with DOWNLOAD_LOCK:
        if IS_DOWNLOADING:
            return
        IS_DOWNLOADING = True
        
    try:
        models_dir = config_manager.get_models_path()
        models_dir.mkdir(parents=True, exist_ok=True)
        
        # Check all missing files across all models
        missing_files = []
        for item in REQUIRED_MODELS:
            for f in item["files"]:
                file_path = models_dir / f["filename"]
                min_size = f.get("min_size", 50)
                if not file_path.exists() or file_path.stat().st_size <= min_size:
                    missing_files.append(f)
                    
        if not missing_files:
            log_info("All required model files are already present.")
            DOWNLOAD_PROGRESS = "Complete"
            return
            
        total_files = len(missing_files)
        log_info(f"Starting model weights download. Total files to download: {total_files}")
        
        for idx, f in enumerate(missing_files):
            filename = f["filename"]
            url = f["url"]
            dest_path = models_dir / filename
            
            log_info(f"[{idx+1}/{total_files}] Downloading model: {filename} ...")
            
            def cb(read_bytes, total_size):
                global DOWNLOAD_PROGRESS
                if total_size > 0:
                    percent = min(100, (read_bytes * 100) // total_size)
                    DOWNLOAD_PROGRESS = f"Downloading {filename}: {percent}% ({read_bytes // (1024*1024)}MB / {total_size // (1024*1024)}MB)"
                else:
                    DOWNLOAD_PROGRESS = f"Downloading {filename}: {read_bytes // (1024*1024)}MB"
                    
            download_file(url, dest_path, filename, progress_callback=cb)
            log_info(f"[SUCCESS] Download completed for {filename}.")
            
        log_info("All missing model weights have been successfully downloaded!")
        DOWNLOAD_PROGRESS = "Complete"
        
    except Exception as e:
        log_error(f"Error downloading models: {e}")
        DOWNLOAD_PROGRESS = f"Failed: {str(e)}"
        
    finally:
        with DOWNLOAD_LOCK:
            IS_DOWNLOADING = False

def trigger_models_download():
    """Trigger the background thread to download missing model weights."""
    t = threading.Thread(target=_download_worker, daemon=True)
    t.start()
