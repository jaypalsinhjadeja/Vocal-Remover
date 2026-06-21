import time
from pathlib import Path
from typing import Tuple
from app.utils.logging import log_info
from app.utils.model_cache import get_cached_separator

def separate_mdxnet(
    input_path: Path,
    output_dir: Path,
    model_dir: Path,
    has_gpu: bool = False,
    segment_size: int = 256,
    overlap: float = 0.1,
    batch_size: int = 1
) -> Tuple[Path, float, float]:
    """
    Run MDX-Net vocal separation on the input file using the model cache.
    Returns: (Path to vocals WAV file, model_load_time, inference_time)
    
    Speed-tuned defaults:
      segment_size=512 (larger segments = fewer iterations)
      overlap=0.1 (was 0.25; less overlap = faster with minimal quality loss)
    """
    log_info(f"Initializing MDX-Net separator for {input_path.name}...")
    log_info(f"  Config: segment_size={segment_size}, overlap={overlap}, batch_size={batch_size}")
    
    # MDX-Net high quality vocals model
    model_name = "UVR-MDX-NET-Voc_FT.onnx"
    
    # Retrieve model from cache (measuring load time if cache miss)
    separator, is_cache_hit, load_time = get_cached_separator(
        model_name=model_name,
        model_dir=model_dir,
        output_dir=output_dir,
        arch_type="mdx",
        params={
            "hop_length": 1024,
            "segment_size": segment_size,
            "overlap": overlap,
            "batch_size": batch_size,
            "enable_denoise": False
        }
    )
    
    log_info("Running MDX-Net separation...")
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
        raise FileNotFoundError("MDX-Net separation finished, but vocals output file was not found.")
        
    log_info(f"MDX-Net completed. Vocals saved at: {vocals_file.name}")
    return vocals_file, load_time, inference_time

