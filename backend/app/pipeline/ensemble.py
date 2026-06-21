import numpy as np
import librosa
from pathlib import Path
from typing import List

from app.pipeline.audio_utils import load_audio, write_audio
from app.utils.logging import log_info

def fuse_spectrograms(vocal_files: List[Path], weights: List[float], primary_index: int = 0) -> np.ndarray:
    """
    Perform Spectrogram Magnitude Fusion on multiple vocal stems.
    
    Parameters:
      vocal_files: List of file paths to separated vocals.
      weights: Weights corresponding to each file (must sum to 1.0).
      primary_index: Index of the model to use for phase reconstruction (defaults to BS-RoFormer).
    """
    log_info(f"Ensembling {len(vocal_files)} vocal stems with weights: {weights}...")
    
    # Load all audio files
    stems = []
    sr = None
    min_samples = float("inf")
    
    for f in vocal_files:
        data, file_sr = load_audio(f)
        stems.append(data)
        if sr is None:
            sr = file_sr
        min_samples = min(min_samples, data.shape[1])
        
    # Truncate all stems to matching length
    stems = [s[:, :min_samples] for s in stems]
    channels = stems[0].shape[0]
    
    # Target output vocals waveform
    ensembled_vocals = np.zeros((channels, min_samples), dtype=np.float32)
    
    # STFT Parameters
    n_fft = 2048
    hop_length = 512
    
    for ch in range(channels):
        log_info(f"Processing channel {ch+1}/{channels} for ensembling...")
        
        # Calculate STFTs
        spectrograms = []
        magnitudes = []
        
        for idx, stem in enumerate(stems):
            stft_res = librosa.stft(stem[ch], n_fft=n_fft, hop_length=hop_length)
            spectrograms.append(stft_res)
            magnitudes.append(np.abs(stft_res))
            
        # Weighted average of magnitudes
        ensembled_magnitude = np.zeros_like(magnitudes[0])
        for mag, w in zip(magnitudes, weights):
            ensembled_magnitude += mag * w
            
        # Reconstruct phase using the primary model (BS-RoFormer, index 0)
        primary_phase = np.angle(spectrograms[primary_index])
        
        # Combine magnitude and phase
        complex_spec = ensembled_magnitude * np.exp(1j * primary_phase)
        
        # Inverse STFT
        ensembled_vocals[ch] = librosa.istft(complex_spec, hop_length=hop_length, length=min_samples)
        
    return ensembled_vocals

def ensemble_stems(
    original_file: Path,
    vocal_files: List[Path],
    weights: List[float],
    output_vocals_path: Path,
    output_inst_path: Path,
    primary_index: int = 0
):
    """
    Combines separated vocals via Spectrogram Magnitude Fusion,
    then derives the Instrumental stem using phase-perfect subtraction.
    """
    # 1. Load original audio
    original_audio, sr = load_audio(original_file)
    
    # 2. Fuse vocals
    vocals_data = fuse_spectrograms(vocal_files, weights, primary_index)
    
    # Align lengths
    min_len = min(original_audio.shape[1], vocals_data.shape[1])
    original_audio = original_audio[:, :min_len]
    vocals_data = vocals_data[:, :min_len]
    
    # 3. Derive Instrumental = Original - Vocals
    log_info("Performing phase-perfect subtraction to generate instrumental...")
    instrumental_data = original_audio - vocals_data
    
    # Clamp to avoid overflow/clipping
    vocals_data = np.clip(vocals_data, -1.0, 1.0)
    instrumental_data = np.clip(instrumental_data, -1.0, 1.0)
    
    # 4. Write output files
    log_info(f"Writing final Vocals stem: {output_vocals_path.name}")
    write_audio(output_vocals_path, vocals_data, sr, format=output_vocals_path.suffix.lstrip("."))
    
    log_info(f"Writing final Instrumental stem: {output_inst_path.name}")
    write_audio(output_inst_path, instrumental_data, sr, format=output_inst_path.suffix.lstrip("."))
