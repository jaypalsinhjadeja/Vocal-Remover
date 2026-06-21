import os
import subprocess
import numpy as np
import soundfile as sf
import librosa
from pathlib import Path
from typing import Tuple, List, Dict, Any, Optional

from app.utils.logging import log_info, log_error

import time as _time

# Global performance tracking accumulators
AUDIO_LOADING_TIME = 0.0
AUDIO_WRITING_TIME = 0.0

def reset_performance_accumulators():
    global AUDIO_LOADING_TIME, AUDIO_WRITING_TIME
    AUDIO_LOADING_TIME = 0.0
    AUDIO_WRITING_TIME = 0.0

def load_audio(path: Path, target_sr: Optional[int] = None) -> Tuple[np.ndarray, int]:
    """Load an audio file losslessly. Returns data of shape (channels, samples) and samplerate."""
    global AUDIO_LOADING_TIME
    start = _time.perf_counter()
    try:
        # Attempt to load with soundfile first (very fast and lossless)
        try:
            data, sr = sf.read(str(path), dtype="float32")
            # Transpose shape (samples, channels) to (channels, samples)
            if len(data.shape) > 1:
                data = data.T
            else:
                data = data.reshape(1, -1)
        except Exception:
            # Fallback to librosa (handles MP3, M4A, etc. using FFmpeg internally)
            log_info(f"Using librosa fallback to load {path.name}")
            data, sr = librosa.load(str(path), sr=None, mono=False, dtype="float32")
            if len(data.shape) == 1:
                data = data.reshape(1, -1)
                
        # Resample if target sample rate is specified and does not match original
        if target_sr and sr != target_sr:
            log_info(f"Resampling audio from {sr}Hz to {target_sr}Hz...")
            resampled_channels = []
            for ch in data:
                resampled_channels.append(librosa.resample(ch, orig_sr=sr, target_sr=target_sr))
            data = np.stack(resampled_channels)
            sr = target_sr
    finally:
        AUDIO_LOADING_TIME += (_time.perf_counter() - start)
        
    return data, sr

def write_audio(path: Path, data: np.ndarray, sr: int, format: str = "wav"):
    """Write audio data shape (channels, samples) to a file."""
    global AUDIO_WRITING_TIME
    start = _time.perf_counter()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        
        # Soundfile expects shape (samples, channels)
        write_data = data.T
        
        if format.lower() == "wav":
            sf.write(str(path), write_data, sr, format="WAV", subtype="PCM_16")
        elif format.lower() == "flac":
            sf.write(str(path), write_data, sr, format="FLAC", subtype="SUB_16")
        elif format.lower() == "mp3":
            # Write temporary WAV first, then convert to MP3 via FFmpeg
            temp_wav = path.with_suffix(".temp.wav")
            try:
                sf.write(str(temp_wav), write_data, sr, format="WAV", subtype="PCM_16")
                
                # Run FFmpeg to encode to MP3 (uses high-quality LAME encoder)
                cmd = [
                    "ffmpeg", "-y", "-i", str(temp_wav),
                    "-codec:a", "libmp3lame", "-qscale:a", "2", str(path)
                ]
                subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception as e:
                log_error(f"FFmpeg MP3 transcoding failed: {e}. Saving WAV fallback.")
                sf.write(str(path.with_suffix(".wav")), write_data, sr, format="WAV")
            finally:
                if temp_wav.exists():
                    temp_wav.unlink()
        else:
            raise ValueError(f"Unsupported output format: {format}")
    finally:
        AUDIO_WRITING_TIME += (_time.perf_counter() - start)

def get_overlapping_chunks(data: np.ndarray, chunk_size_sec: float, overlap_sec: float, sr: int) -> List[Dict[str, Any]]:
    """Slice audio waveform (channels, samples) into overlapping window chunks."""
    channels, total_samples = data.shape
    chunk_samples = int(chunk_size_sec * sr)
    overlap_samples = int(overlap_sec * sr)
    step_samples = chunk_samples - overlap_samples
    
    if step_samples <= 0:
        raise ValueError("Overlap duration cannot exceed or equal chunk size.")
        
    chunks = []
    start = 0
    
    while start < total_samples:
        end = min(start + chunk_samples, total_samples)
        chunk_data = data[:, start:end]
        
        # Pad final chunk if it is shorter than chunk_samples
        if chunk_data.shape[1] < chunk_samples:
            pad_width = chunk_samples - chunk_data.shape[1]
            chunk_data = np.pad(chunk_data, ((0, 0), (0, pad_width)), mode="constant")
            
        chunks.append({
            "start_sample": start,
            "end_sample": end,
            "data": chunk_data
        })
        
        if end == total_samples:
            break
        start += step_samples
        
    return chunks

def stitch_chunks_ola(chunks: List[Dict[str, Any]], total_samples: int, chunk_size_sec: float, overlap_sec: float, sr: int, channels: int) -> np.ndarray:
    """Stitch overlapping chunks back together using Overlap-Add with custom cross-fade windows."""
    chunk_samples = int(chunk_size_sec * sr)
    overlap_samples = int(overlap_sec * sr)
    
    # Output arrays
    output = np.zeros((channels, total_samples), dtype=np.float32)
    weight_accumulator = np.zeros(total_samples, dtype=np.float32)
    
    # Define Hann cross-fade window functions
    # Transition overlap curves
    t = np.linspace(0, np.pi / 2, overlap_samples)
    fade_in = np.sin(t) ** 2
    fade_out = np.cos(t) ** 2
    
    # Standard chunk window: flat middle, fade sides
    window = np.ones(chunk_samples, dtype=np.float32)
    window[:overlap_samples] = fade_in
    window[-overlap_samples:] = fade_out
    
    for idx, chunk in enumerate(chunks):
        start = chunk["start_sample"]
        end = chunk["end_sample"]
        data = chunk["data"]  # (channels, chunk_samples)
        
        # Determine current window profile
        chunk_window = window.copy()
        
        # If it is the first chunk, do not fade in the absolute beginning
        if idx == 0:
            chunk_window[:overlap_samples] = 1.0
            
        # If it is the last chunk, do not fade out the absolute end
        if idx == len(chunks) - 1:
            chunk_window[-overlap_samples:] = 1.0
            
        # Apply windowing to chunk data
        windowed_data = data * chunk_window
        
        # Overlap add
        chunk_len = end - start
        output[:, start:end] += windowed_data[:, :chunk_len]
        weight_accumulator[start:end] += chunk_window[:chunk_len]
        
    # Normalize by accumulated weights to prevent scaling issues at intersections
    # Wherever accumulator is zero (should not happen), set to 1.0 to avoid division by zero
    weight_accumulator[weight_accumulator == 0.0] = 1.0
    output /= weight_accumulator
    
    return output
