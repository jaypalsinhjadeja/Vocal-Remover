import time
from pathlib import Path
from typing import Tuple
from app.utils.logging import log_info
from app.utils.model_cache import get_cached_separator

def separate_roformer(
    input_path: Path,
    output_dir: Path,
    model_dir: Path,
    has_gpu: bool = False,
    segment_size: int = 512,
    overlap: int = 2,
    batch_size: int = 1
) -> Tuple[Path, float, float]:
    """
    Run BS-RoFormer vocal separation on the input file using the model cache.
    Returns: (Path to vocals WAV file, model_load_time, inference_time)
    
    Speed-tuned defaults:
      segment_size=512 (larger segments = fewer chunks)
      overlap=2 (was 8 by default; fewer overlap passes = much faster)
    """
    log_info(f"Initializing BS-RoFormer separator for {input_path.name}...")
    log_info(f"  Config: segment_size={segment_size}, overlap={overlap}, batch_size={batch_size}")
    
    # BS-RoFormer standard high-quality model
    model_name = "model_bs_roformer_ep_317_sdr_12.9755.ckpt"
    
    # Retrieve model from cache (measuring load time if cache miss)
    separator, is_cache_hit, load_time = get_cached_separator(
        model_name=model_name,
        model_dir=model_dir,
        output_dir=output_dir,
        arch_type="mdxc",
        params={
            "segment_size": segment_size,
            "overlap": overlap,
            "batch_size": batch_size
        }
    )
    
    log_info("Running BS-RoFormer separation...")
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
        raise FileNotFoundError("BS-RoFormer separation finished, but vocals output file was not found.")
        
    log_info(f"BS-RoFormer completed. Vocals saved at: {vocals_file.name}")
    return vocals_file, load_time, inference_time

