import sys

def get_hardware_status() -> dict:
    """Detect GPU hardware and library acceleration capabilities."""
    status = {
        "device": "cpu",
        "gpu_name": None,
        "vram_gb": None,
        "onnx_provider": "CPUExecutionProvider",
        "has_cuda": False
    }
    
    try:
        import torch
        if torch.cuda.is_available():
            status["has_cuda"] = True
            status["device"] = "cuda"
            status["gpu_name"] = torch.cuda.get_device_name(0)
            
            # Get VRAM details
            props = torch.cuda.get_device_properties(0)
            status["vram_gb"] = round(props.total_memory / (1024 ** 3), 2)
    except Exception as e:
        print(f"Error checking PyTorch CUDA: {e}")
        
    try:
        import onnxruntime as ort
        available_providers = ort.get_available_providers()
        if "CUDAExecutionProvider" in available_providers and status["has_cuda"]:
            status["onnx_provider"] = "CUDAExecutionProvider"
        else:
            status["onnx_provider"] = "CPUExecutionProvider"
    except Exception as e:
        print(f"Error checking ONNX Runtime providers: {e}")
        
    return status

if __name__ == "__main__":
    # If run directly, print hardware diagnostic info
    import json
    print(json.dumps(get_hardware_status(), indent=4))
