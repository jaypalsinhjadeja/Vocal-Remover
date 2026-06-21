import os
import shutil
import time
import sys
from pathlib import Path
import traceback
from typing import List

from app.config import config_manager
from app.hardware import get_hardware_status
from app.utils.logging import log_info, log_error, log_warning
from app.utils.task_runner import job_manager
from app.pipeline.roformer import separate_roformer
from app.pipeline.mdxnet import separate_mdxnet
from app.pipeline.demucs import separate_demucs
from app.pipeline.ensemble import ensemble_stems
from app.pipeline.audio_utils import load_audio, write_audio

def sanitize_filename(filename: str) -> str:
    """Remove Windows illegal characters from song names."""
    illegal_chars = ['<', '>', ':', '"', '/', '\\', '|', '?', '*']
    name = Path(filename).stem
    ext = Path(filename).suffix
    for char in illegal_chars:
        name = name.replace(char, "_")
    return f"{name}{ext}"

# ────────────────────────────────────────────────────────────────────
# Quality Mode Profiles
#
# Each profile defines which models to run and their speed parameters.
# The key insight: online tools like vocalremover.org use a SINGLE
# model with minimal overlap — that's why they're fast.
#
# Overlap & segment settings have the biggest impact on speed:
#   - Fewer overlap passes = proportionally fewer chunks to process
#   - Larger segments = fewer total chunks (but more memory per chunk)
# ────────────────────────────────────────────────────────────────────

QUALITY_PROFILES = {
    "fast": {
        # Target: 1-2 min for a 10 min file on CPU
        # Strategy: MDX-Net only, maximum speed, no ensemble
        "models": ["mdxnet"],
        "mdxnet": {"segment_size": 256, "overlap": 0.05, "batch_size": 1},
        "weights": [1.0],
        "description": "MDX-Net only — fastest, good quality"
    },
    "high": {
        # Target: 3-5 min for a 10 min file on CPU
        # Strategy: BS-RoFormer only with speed-tuned params, no ensemble
        "models": ["roformer"],
        "roformer": {"segment_size": 512, "overlap": 2, "batch_size": 1},
        "weights": [1.0],
        "description": "BS-RoFormer only — fast, excellent quality"
    },
    "max": {
        # Target: 5-10 min for a 10 min file on CPU
        # Strategy: BS-RoFormer + MDX-Net ensemble (dropped Demucs — slow, minimal gain)
        "models": ["roformer", "mdxnet"],
        "roformer": {"segment_size": 512, "overlap": 4, "batch_size": 1},
        "mdxnet": {"segment_size": 256, "overlap": 0.1, "batch_size": 1},
        "weights": [0.65, 0.35],
        "description": "BS-RoFormer + MDX-Net ensemble — best quality"
    }
}

def run_separation_pipeline(
    job_id: str,
    input_file: Path,
    original_filename: str,
    quality: str,
    output_format: str
):
    """
    Main source separation worker thread function.
    Runs selected models, ensembles results, exports, and cleans up.
    """
    start_time = time.time()
    
    # Create unique temp workspace folder inside cache
    temp_workspace = config_manager.get_cache_path() / job_id
    temp_workspace.mkdir(parents=True, exist_ok=True)
    
    # Final target outputs configuration
    safe_name = sanitize_filename(original_filename)
    safe_stem = Path(safe_name).stem
    
    out_dir = config_manager.get_output_path()
    final_vocals_path = out_dir / f"{safe_stem}_(Vocals).{output_format.lower()}"
    final_inst_path = out_dir / f"{safe_stem}_(Instrumental).{output_format.lower()}"
    
    # Load quality profile
    profile = QUALITY_PROFILES.get(quality.lower(), QUALITY_PROFILES["fast"])
    
    log_info(f"Starting separation job: {job_id}")
    log_info(f"Target format: {output_format.upper()}, Quality Mode: {quality.upper()}")
    log_info(f"Pipeline: {profile['description']}")
    
    # Log system details
    hw = get_hardware_status()
    device_info = f"device: {hw['device'].upper()}"
    if hw["gpu_name"]:
        device_info += f" ({hw['gpu_name']}, {hw['vram_gb']}GB VRAM)"
    log_info(f"Running on local hardware -> {device_info}")

    try:
        job_manager.check_cancelled()
        models_dir = config_manager.get_models_path()
        has_gpu = hw["device"] == "cuda"
        
        # Check and download missing models for the selected quality level
        from app.utils.model_manager import get_missing_files_for_quality, download_file
        missing = get_missing_files_for_quality(quality)
        if missing:
            log_info(f"Required model weights are missing for {quality.upper()} quality mode.")
            log_info("Starting automatic download of missing weights...")
            
            total_files = len(missing)
            for idx, f in enumerate(missing):
                job_manager.check_cancelled()
                filename = f["filename"]
                url = f["url"]
                dest_path = models_dir / filename
                
                log_info(f"[{idx+1}/{total_files}] Downloading model: {filename}...")
                
                last_logged_pct = -10
                def cb(read_bytes, total_size):
                    nonlocal last_logged_pct
                    if total_size > 0:
                        percent = min(100, (read_bytes * 100) // total_size)
                        if percent >= last_logged_pct + 10:
                            log_info(f"Downloading {filename}: {percent}% ({read_bytes // (1024*1024)}MB / {total_size // (1024*1024)}MB)")
                            last_logged_pct = percent
                    else:
                        if read_bytes % (5 * 1024 * 1024) == 0:
                            log_info(f"Downloading {filename}: {read_bytes // (1024*1024)}MB downloaded")
                            
                download_file(url, dest_path, filename, progress_callback=cb)
                log_info(f"[SUCCESS] Download completed for {filename}.")
                
            log_info("All missing model weights have been successfully downloaded!")
        
        # ── Run Models ──────────────────────────────────────────────
        
        from app.pipeline.audio_utils import reset_performance_accumulators, AUDIO_LOADING_TIME, AUDIO_WRITING_TIME
        reset_performance_accumulators()
        
        model_load_time_total = 0.0
        inference_time_total = 0.0
        fusion_time_total = 0.0
        
        model_list = profile["models"]
        total_models = len(model_list)
        vocal_stems: List[Path] = []
        
        for model_idx, model_name in enumerate(model_list):
            job_manager.check_cancelled()
            
            # Calculate progress range for this model
            progress_start = 10 + int((80 / total_models) * model_idx)
            step_label = f"Running Model {model_idx+1}/{total_models}: "
            
            if model_name == "roformer":
                params = profile["roformer"]
                job_manager.update_progress(progress_start, step_label + "BS-RoFormer...")
                vocals, m_load, m_inf = separate_roformer(
                    input_file, temp_workspace, models_dir, has_gpu,
                    segment_size=params["segment_size"],
                    overlap=params["overlap"],
                    batch_size=params["batch_size"]
                )
                model_load_time_total += m_load
                inference_time_total += m_inf
                
            elif model_name == "mdxnet":
                params = profile["mdxnet"]
                job_manager.update_progress(progress_start, step_label + "MDX-Net...")
                vocals, m_load, m_inf = separate_mdxnet(
                    input_file, temp_workspace, models_dir, has_gpu,
                    segment_size=params["segment_size"],
                    overlap=params["overlap"],
                    batch_size=params["batch_size"]
                )
                model_load_time_total += m_load
                inference_time_total += m_inf
                
            elif model_name == "demucs":
                params = profile.get("demucs", {"shifts": 1, "overlap": 0.1})
                job_manager.update_progress(progress_start, step_label + "HT-Demucs v4...")
                vocals, m_load, m_inf = separate_demucs(
                    input_file, temp_workspace, models_dir, has_gpu,
                    shifts=params["shifts"],
                    overlap=params["overlap"]
                )
                model_load_time_total += m_load
                inference_time_total += m_inf
            else:
                continue
                
            vocal_stems.append(vocals)
        
        weights = profile["weights"]
        
        # ── Single model: skip ensemble overhead ────────────────────
        
        if len(vocal_stems) == 1:
            job_manager.update_progress(90, "Exporting final tracks (direct)...")
            log_info("Single model mode — skipping ensemble, using direct output.")
            
            # Load the single vocal stem
            vocals_data, sr = load_audio(vocal_stems[0])
            
            # Load original for instrumental subtraction
            original_audio, orig_sr = load_audio(input_file)
            
            # Align lengths
            min_len = min(original_audio.shape[1], vocals_data.shape[1])
            original_audio = original_audio[:, :min_len]
            vocals_data = vocals_data[:, :min_len]
            
            # Derive instrumental
            import numpy as np
            instrumental_data = original_audio - vocals_data
            vocals_data = np.clip(vocals_data, -1.0, 1.0)
            instrumental_data = np.clip(instrumental_data, -1.0, 1.0)
            
            # Write final output files
            log_info(f"Saving Vocals to output: {final_vocals_path.name}")
            write_audio(final_vocals_path, vocals_data, sr, format=output_format)
            
            log_info(f"Saving Instrumental to output: {final_inst_path.name}")
            write_audio(final_inst_path, instrumental_data, sr, format=output_format)
            
        else:
            # ── Multi-model: ensemble via spectrogram fusion ────────
            
            job_manager.update_progress(85, "Merging stems (Spectrogram Fusion)...")
            
            temp_vocals = temp_workspace / "fused_vocals.wav"
            temp_inst = temp_workspace / "fused_instrumental.wav"
            
            # Measure pure fusion time (isolated from loading and writing inside ensemble_stems)
            from app.pipeline import audio_utils
            write_before = audio_utils.AUDIO_WRITING_TIME
            load_before = audio_utils.AUDIO_LOADING_TIME
            
            t_fusion_start = time.perf_counter()
            ensemble_stems(
                original_file=input_file,
                vocal_files=vocal_stems,
                weights=weights,
                output_vocals_path=temp_vocals,
                output_inst_path=temp_inst,
                primary_index=0
            )
            t_fusion_raw = time.perf_counter() - t_fusion_start
            
            write_during = audio_utils.AUDIO_WRITING_TIME - write_before
            load_during = audio_utils.AUDIO_LOADING_TIME - load_before
            fusion_time_total = max(0.0, t_fusion_raw - write_during - load_during)
            
            job_manager.check_cancelled()
            
            # Export and format conversion
            job_manager.update_progress(95, "Exporting final tracks...")
            
            log_info(f"Saving Vocals to output: {final_vocals_path.name}")
            v_data, sr = load_audio(temp_vocals)
            write_audio(final_vocals_path, v_data, sr, format=output_format)
            
            log_info(f"Saving Instrumental to output: {final_inst_path.name}")
            i_data, sr = load_audio(temp_inst)
            write_audio(final_inst_path, i_data, sr, format=output_format)
        
        # Log elapsed time and show detailed performance report
        elapsed_sec = time.time() - start_time
        
        from app.pipeline import audio_utils
        log_info("==================================================")
        log_info("        PERFORMANCE ARCHITECTURE PROFILE         ")
        log_info("==================================================")
        log_info(f"- Audio Loading Time : {audio_utils.AUDIO_LOADING_TIME:.2f}s")
        log_info(f"- Model Loading Time : {model_load_time_total:.2f}s")
        log_info(f"- Inference Time     : {inference_time_total:.2f}s")
        log_info(f"- Fusion Math Time   : {fusion_time_total:.2f}s")
        log_info(f"- Export / Write Time: {audio_utils.AUDIO_WRITING_TIME:.2f}s")
        log_info("--------------------------------------------------")
        log_info(f"- Total Pipeline Time: {elapsed_sec:.2f}s")
        log_info("==================================================")
        
        # Complete the task
        job_manager.complete_job(
            vocals_path=str(final_vocals_path.resolve()),
            instrumental_path=str(final_inst_path.resolve())
        )
        
    except InterruptedError as e:
        log_warning(f"Job aborted: {e}")
        
    except Exception as e:
        log_error(f"Pipeline crash: {str(e)}")
        print(traceback.format_exc(), sys.stderr)
        job_manager.fail_job(str(e))
        
    finally:
        # --- Mandatory File Cleanups ---
        log_info("Cleaning up temporary processing files...")
        
        if temp_workspace.exists():
            shutil.rmtree(temp_workspace, ignore_errors=True)
            
        if input_file.exists():
            try:
                input_file.unlink()
            except Exception as e:
                log_error(f"Could not delete uploaded cache file {input_file.name}: {e}")
                
        # Force garbage collection and free up memory
        import gc
        gc.collect()
        try:
            import torch
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            pass
            
        log_info("Cleanup finished.")
