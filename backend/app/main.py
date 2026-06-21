import os
import sys
import uuid
import queue
import asyncio
import threading
from pathlib import Path
from typing import Dict, Any
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from app.config import config_manager, WORKSPACE_DIR
from app.hardware import get_hardware_status
from app.utils.logging import log_info, log_error, register_log_subscriber, unregister_log_subscriber
from app.utils.task_runner import job_manager
from app.utils.tuner import apply_engine_tuning
from app.utils.model_cache import preload_default_models, cleanup_model_cache
import threading

app = FastAPI(title="Ultimate Local AI Vocal Remover API")

# Apply engine tuning at app initialization
apply_engine_tuning(
    intra=6,             # Tuned to optimize core usage on Intel CPUs (provides 2.2x speedup)
    inter=1,             # Standard sequential operator optimization
    exec_mode="sequential",
    opt_level="all",
    pytorch_threads=6    # Conserves CPU P-cores and prevents thread contention
)

@app.on_event("startup")
def startup_event():
    log_info("FastAPI backend started. Launching asynchronous model pre-loading...")
    threading.Thread(target=preload_default_models, daemon=True).start()

@app.on_event("shutdown")
def shutdown_event():
    log_info("FastAPI backend shutting down. Performing memory cleanup...")
    cleanup_model_cache()

# Allow localhost CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Local-first app
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ConfigUpdateRequest(BaseModel):
    output_dir: str
    cache_dir: str

def get_audio_metadata(file_path: Path) -> Dict[str, Any]:
    """Extract audio metadata (duration, format, sample rate, channels) using pydub/mediainfo."""
    metadata = {
        "duration_seconds": 0.0,
        "sample_rate_hz": 44100,
        "bit_depth_bits": 16,
        "channels": 2,
        "format": file_path.suffix.lstrip(".").upper()
    }
    
    try:
        from pydub.utils import mediainfo
        info = mediainfo(str(file_path))
        if info:
            metadata["duration_seconds"] = float(info.get("duration", 0.0))
            metadata["sample_rate_hz"] = int(info.get("sample_rate", 44100))
            metadata["channels"] = int(info.get("channels", 2))
            
            # Estimate bit depth
            bits = info.get("bits_per_sample")
            if bits:
                metadata["bit_depth_bits"] = int(bits)
            elif "pcm" in info.get("codec_name", "").lower():
                metadata["bit_depth_bits"] = 16  # standard PCM default
            else:
                metadata["bit_depth_bits"] = 16  # standard fallback
    except Exception as e:
        log_error(f"Error extracting metadata from {file_path.name}: {e}")
        # Use basic librosa/soundfile fallback if available
        try:
            import soundfile as sf
            info = sf.info(str(file_path))
            metadata["duration_seconds"] = info.duration
            metadata["sample_rate_hz"] = info.samplerate
            metadata["channels"] = info.channels
            if hasattr(info, "subtype"):
                # e.g., 'PCM_16', 'PCM_24', 'FLOAT'
                if "16" in info.subtype:
                    metadata["bit_depth_bits"] = 16
                elif "24" in info.subtype:
                    metadata["bit_depth_bits"] = 24
                elif "32" in info.subtype or "FLOAT" in info.subtype:
                    metadata["bit_depth_bits"] = 32
        except Exception as e2:
            log_error(f"Fallback metadata check also failed: {e2}")
            
    return metadata

# --- Endpoints ---

@app.get("/api/hardware")
def get_hardware():
    return get_hardware_status()

@app.get("/api/models")
def get_models():
    from app.utils.model_manager import get_models_report
    return get_models_report()

@app.post("/api/models/download")
def download_models():
    from app.utils.model_manager import trigger_models_download
    trigger_models_download()
    return {"status": "started"}

@app.get("/api/config")
def get_config():
    return config_manager.settings.model_dump()

@app.post("/api/config")
def update_config(req: ConfigUpdateRequest):
    # Verify directories can be written to
    out_path = Path(req.output_dir)
    cache_path = Path(req.cache_dir)
    
    try:
        out_path.mkdir(parents=True, exist_ok=True)
        cache_path.mkdir(parents=True, exist_ok=True)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to create or access directories: {str(e)}")
        
    config_manager.update_settings({
        "output_dir": str(out_path.resolve()),
        "cache_dir": str(cache_path.resolve())
    })
    return config_manager.settings.model_dump()

@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    cache_dir = config_manager.get_cache_path()
    # Save file with safe names
    file_id = str(uuid.uuid4())
    safe_filename = f"{file_id}_{file.filename}"
    dest_path = cache_dir / safe_filename
    
    try:
        with open(dest_path, "wb") as buffer:
            shutil_buffer_size = 1024 * 1024  # 1MB blocks
            while True:
                chunk = await file.read(shutil_buffer_size)
                if not chunk:
                    break
                buffer.write(chunk)
                
        # Parse metadata
        meta = get_audio_metadata(dest_path)
        
        return {
            "cached_filename": safe_filename,
            "original_filename": file.filename,
            "file_size_bytes": dest_path.stat().st_size,
            "duration_seconds": meta["duration_seconds"],
            "sample_rate_hz": meta["sample_rate_hz"],
            "bit_depth_bits": meta["bit_depth_bits"],
            "channels": meta["channels"],
            "format": meta["format"]
        }
    except Exception as e:
        if dest_path.exists():
            dest_path.unlink()
        log_error(f"Upload failed for {file.filename}: {e}")
        raise HTTPException(status_code=500, detail=f"File saving failed: {str(e)}")

@app.post("/api/separate")
def start_separation(
    cached_filename: str = Form(...),
    original_filename: str = Form(...),
    quality: str = Form(...),
    output_format: str = Form(...)
):
    cache_dir = config_manager.get_cache_path()
    input_file = cache_dir / cached_filename
    
    if not input_file.exists():
        raise HTTPException(status_code=404, detail="Uploaded file not found in cache.")
        
    job_id = str(uuid.uuid4())
    
    try:
        job_manager.create_job(job_id, original_filename, quality, output_format)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Import pipeline separation logic here to avoid circular dependencies
    from app.pipeline.separator import run_separation_pipeline
    
    # Run pipeline in background thread
    t = threading.Thread(
        target=run_separation_pipeline,
        args=(job_id, input_file, original_filename, quality, output_format),
        daemon=True
    )
    t.start()
    
    return {"job_id": job_id, "status": "started"}

@app.post("/api/cancel")
def cancel_separation():
    cancelled = job_manager.cancel_job()
    if not cancelled:
        return {"status": "ignored", "message": "No active separation job was running."}
    return {"status": "cancelled"}

@app.get("/api/job")
def get_active_job():
    job = job_manager.get_job()
    if not job:
        return {"status": "idle"}
    return job_manager.serialize_job(job)

@app.get("/api/download")
def download_audio_file(file_path: str):
    """Secure file downloader with path traversal protection."""
    out_dir = config_manager.get_output_path()
    requested_path = Path(file_path)
    
    # Resolve absolute paths to ensure target is within output folder
    try:
        resolved_out = out_dir.resolve()
        resolved_requested = requested_path.resolve()
        
        # Verify requested_path is inside out_dir
        if not str(resolved_requested).startswith(str(resolved_out)):
            raise HTTPException(status_code=403, detail="Access denied. Path is outside outputs folder.")
            
        if not resolved_requested.exists():
            raise HTTPException(status_code=404, detail="Requested file not found.")
            
        return FileResponse(
            path=str(resolved_requested),
            media_type="audio/wav",
            filename=resolved_requested.name
        )
    except Exception as e:
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(status_code=500, detail=f"Download error: {str(e)}")

# --- WebSockets Channels ---

@app.websocket("/api/ws/progress")
async def websocket_progress(websocket: WebSocket):
    await websocket.accept()
    q = job_manager.register_progress_subscriber()
    try:
        while True:
            # Poll for updates
            try:
                # websocket needs to yield control to event loop periodically
                data = q.get_nowait()
                await websocket.send_json(data)
            except queue.Empty:
                await asyncio.sleep(0.1)
    except WebSocketDisconnect:
        pass
    except Exception as e:
        log_error(f"Progress websocket error: {e}")
    finally:
        job_manager.unregister_progress_subscriber(q)

@app.websocket("/api/ws/logs")
async def websocket_logs(websocket: WebSocket):
    await websocket.accept()
    q = register_log_subscriber()
    try:
        while True:
            try:
                msg = q.get_nowait()
                await websocket.send_text(msg)
            except queue.Empty:
                await asyncio.sleep(0.1)
    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"Logs websocket error: {e}")
    finally:
        unregister_log_subscriber(q)

# Mount Next.js frontend static build
static_dir = WORKSPACE_DIR / "backend" / "static"
if static_dir.exists():
    app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")
else:
    # If static is not built yet, register a dummy route for index page to notify user
    @app.get("/")
    def index():
        return JSONResponse({
            "message": "Welcome to Ultimate Local AI Vocal Remover API. Frontend static files are not compiled yet. Run 'install.bat' to compile the React frontend."
        })
