import torch
import onnxruntime as ort
from app.utils.logging import log_info

# Original ONNX Runtime session initializer reference
_original_InferenceSession_init = ort.InferenceSession.__init__

def apply_engine_tuning(
    intra: int = None,
    inter: int = None,
    exec_mode: str = "sequential",
    opt_level: str = "all",
    pytorch_threads: int = None
):
    """
    Hook and optimize ONNX Runtime and PyTorch inference engines globally.
    """
    # 1. Resolve ONNX Runtime parameters
    mode_val = ort.ExecutionMode.ORT_SEQUENTIAL
    if exec_mode.lower() == "parallel":
        mode_val = ort.ExecutionMode.ORT_PARALLEL
        
    opt_val = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    if opt_level.lower() == "none":
        opt_val = ort.GraphOptimizationLevel.ORT_DISABLE_ALL
    elif opt_level.lower() == "basic":
        opt_val = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
    elif opt_level.lower() == "extended":
        opt_val = ort.GraphOptimizationLevel.ORT_ENABLE_EXTENDED

    # Monkey-patch ONNX Runtime InferenceSession
    def tuned_InferenceSession_init(self, path_or_bytes, sess_options=None, providers=None, provider_options=None, **kwargs):
        if sess_options is None:
            sess_options = ort.SessionOptions()
            
        if intra is not None:
            sess_options.intra_op_num_threads = intra
        if inter is not None:
            sess_options.inter_op_num_threads = inter
            
        sess_options.execution_mode = mode_val
        sess_options.graph_optimization_level = opt_val
        
        log_info(
            f"[ONNX TUNER] Creating session for model. SessionOptions: "
            f"intra={sess_options.intra_op_num_threads}, "
            f"inter={sess_options.inter_op_num_threads}, "
            f"mode={sess_options.execution_mode}, "
            f"opt_level={sess_options.graph_optimization_level}"
        )
        _original_InferenceSession_init(self, path_or_bytes, sess_options, providers, provider_options, **kwargs)
        
    ort.InferenceSession.__init__ = tuned_InferenceSession_init
    log_info(f"[ENGINE TUNER] Hooked ONNX Runtime: intra={intra}, inter={inter}, execution_mode={exec_mode}, opt_level={opt_level}")

    # 2. PyTorch Thread Optimization
    if pytorch_threads is not None:
        torch.set_num_threads(pytorch_threads)
        log_info(f"[ENGINE TUNER] Configured PyTorch threads to: {pytorch_threads}")
    
    # 3. PyTorch Inference Mode Override
    # Replace torch.no_grad with torch.inference_mode for autograd overhead avoidance
    torch.no_grad = torch.inference_mode
    log_info("[ENGINE TUNER] Substituted torch.no_grad with torch.inference_mode.")
