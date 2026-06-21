import os
import gc
import time
from pathlib import Path
from typing import Dict, Any, Tuple
from audio_separator.separator import Separator
from app.utils.logging import log_info, log_error

_SEPARATOR_CACHE: Dict[str, Separator] = {}

def get_cached_separator(
    model_name: str,
    model_dir: Path,
    output_dir: Path,
    arch_type: str,  # "mdx", "mdxc", or "demucs"
    params: dict
) -> Tuple[Separator, bool, float]:
    """
    Retrieve a cached Separator instance for model_name, or load it if not cached.
    Returns: (separator_instance, is_cache_hit, load_duration)
    """
    global _SEPARATOR_CACHE
    
    if model_name in _SEPARATOR_CACHE:
        log_info(f"[MODEL CACHE] Cache HIT for {model_name}. Reusing resident model.")
        separator = _SEPARATOR_CACHE[model_name]
        
        # Synchronize configuration attributes
        separator.output_dir = str(output_dir)
        separator.output_format = "wav"
        separator.output_single_stem = "Vocals"
        
        if separator.model_instance:
            separator.model_instance.output_dir = str(output_dir)
            separator.model_instance.output_format = "wav"
            separator.model_instance.output_single_stem = "Vocals"
            
            # Sync parameters based on architecture
            if arch_type == "mdxc":
                separator.model_instance.segment_size = params.get("segment_size", 512)
                separator.model_instance.overlap = params.get("overlap", 2)
                separator.model_instance.batch_size = params.get("batch_size", 1)
            elif arch_type == "mdx":
                separator.model_instance.segment_size = params.get("segment_size", 256)
                separator.model_instance.overlap = params.get("overlap", 0.05)
                separator.model_instance.batch_size = params.get("batch_size", 1)
                separator.model_instance.hop_length = params.get("hop_length", 1024)
                separator.model_instance.enable_denoise = params.get("enable_denoise", False)
            elif arch_type == "demucs":
                separator.model_instance.overlap = params.get("overlap", 0.1)
                separator.model_instance.shifts = params.get("shifts", 1)
                
        return separator, True, 0.0

    log_info(f"[MODEL CACHE] Cache MISS for {model_name}. Loading weights...")
    start_time = time.perf_counter()
    
    ctor_params = {}
    if arch_type == "mdxc":
        ctor_params["mdxc_params"] = params
    elif arch_type == "mdx":
        ctor_params["mdx_params"] = params
    elif arch_type == "demucs":
        ctor_params["demucs_params"] = params

    separator = Separator(
        output_dir=str(output_dir),
        model_file_dir=str(model_dir),
        output_format="wav",
        output_single_stem="Vocals",
        **ctor_params
    )
    separator.load_model(model_name)
    
    _SEPARATOR_CACHE[model_name] = separator
    load_duration = time.perf_counter() - start_time
    log_info(f"[MODEL CACHE] Loaded model {model_name} in {load_duration:.2f}s.")
    
    return separator, False, load_duration

def preload_default_models():
    """Pre-load the default models if their weights exist in the models directory."""
    from app.config import config_manager
    models_dir = config_manager.get_models_path()
    
    # 1. MDX-Net
    mdx_file = models_dir / "UVR-MDX-NET-Voc_FT.onnx"
    if mdx_file.exists():
        try:
            log_info("[MODEL CACHE] Pre-loading MDX-Net model...")
            get_cached_separator(
                model_name="UVR-MDX-NET-Voc_FT.onnx",
                model_dir=models_dir,
                output_dir=config_manager.get_output_path(),
                arch_type="mdx",
                params={"hop_length": 1024, "segment_size": 256, "overlap": 0.1, "batch_size": 1, "enable_denoise": False}
            )
        except Exception as e:
            log_error(f"[MODEL CACHE] Failed to pre-load MDX-Net: {e}")
            
    # 2. BS-RoFormer
    roformer_ckpt = models_dir / "model_bs_roformer_ep_317_sdr_12.9755.ckpt"
    roformer_yaml = models_dir / "model_bs_roformer_ep_317_sdr_12.9755.yaml"
    if roformer_ckpt.exists() and roformer_yaml.exists():
        try:
            log_info("[MODEL CACHE] Pre-loading BS-RoFormer model...")
            get_cached_separator(
                model_name="model_bs_roformer_ep_317_sdr_12.9755.ckpt",
                model_dir=models_dir,
                output_dir=config_manager.get_output_path(),
                arch_type="mdxc",
                params={"segment_size": 512, "overlap": 4, "batch_size": 1}
            )
        except Exception as e:
            log_error(f"[MODEL CACHE] Failed to pre-load BS-RoFormer: {e}")

def cleanup_model_cache():
    """Unload all models and clean up RAM/VRAM."""
    global _SEPARATOR_CACHE
    log_info("[MODEL CACHE] Cleaning up model cache and releasing memory...")
    
    for model_name, separator in list(_SEPARATOR_CACHE.items()):
        if separator.model_instance:
            if hasattr(separator.model_instance, "model"):
                del separator.model_instance.model
            if hasattr(separator.model_instance, "demucs_model_instance"):
                del separator.model_instance.demucs_model_instance
            if hasattr(separator.model_instance, "model_run"):
                del separator.model_instance.model_run
            del separator.model_instance
        del _SEPARATOR_CACHE[model_name]
        
    _SEPARATOR_CACHE.clear()
    gc.collect()
    
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:
        pass
    log_info("[MODEL CACHE] Cleanup completed.")
