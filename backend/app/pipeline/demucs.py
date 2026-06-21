import time
from pathlib import Path
from typing import Tuple
from app.utils.logging import log_info
from app.utils.model_cache import get_cached_separator

def separate_demucs(
    input_path: Path,
    output_dir: Path,
    model_dir: Path,
    has_gpu: bool = False,
    shifts: int = 1,
    overlap: float = 0.1
) -> Tuple[Path, float, float]:
    """
    Run HT-Demucs v4 vocal separation on the input file using the model cache.
    Returns: (Path to vocals WAV file, model_load_time, inference_time)
    
    Speed-tuned defaults:
      shifts=1 (was 2; halves the processing time)
      overlap=0.1 (was 0.25; fewer overlapping segments)
    """
    log_info(f"Initializing HT-Demucs separator for {input_path.name}...")
    log_info(f"  Config: shifts={shifts}, overlap={overlap}")
    
    # HT-Demucs v4 fine-tuned model
    model_name = "htdemucs_ft.yaml"
    
    # Retrieve model from cache (measuring load time if cache miss)
    separator, is_cache_hit, load_time = get_cached_separator(
        model_name=model_name,
        model_dir=model_dir,
        output_dir=output_dir,
        arch_type="demucs",
        params={
            "segment_size": "Default",
            "shifts": shifts,
            "overlap": overlap,
            "segments_enabled": True
        }
    )
    
    log_info("Running HT-Demucs separation...")
    inference_start = time.perf_counter()
    output_files = separator.separate(str(input_path))
    inference_time = time.perf_counter() - inference_start
    
    # Find the vocals file in output_files list
    vocals_file = None
    for f in output_files:
        if "vocals" in f.lower():
            vocals_file = output_dir / f
            break
            
    if not vocals_file or not vocals_file.exists():
        raise FileNotFoundError("HT-Demucs separation finished, but vocals output file was not found.")
        
    log_info(f"HT-Demucs completed. Vocals saved at: {vocals_file.name}")
    return vocals_file, load_time, inference_time

