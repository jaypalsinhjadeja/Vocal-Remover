# Ultimate Local AI Vocal Remover

This is a local-first, offline-ready, single-user desktop application designed to achieve the highest possible vocal and instrumental source-separation quality.

The application runs entirely on your local machine, serving the user interface in a standard web browser at `http://localhost:8000`. No cloud servers, remote APIs, tracking, or telemetry are used.

---

## Technical Features

* **State-of-the-Art Source Separation**: Integrates **BS-RoFormer**, **MDX-Net**, and **HT-Demucs v4** model architectures.
* **Spectrogram Magnitude Fusion (Ensembling)**: Blends magnitude spectrogram outputs from multiple models to achieve superior, artifact-free stem extraction, using the phase of the primary model (BS-RoFormer).
* **Mathematical Completeness**: Derives the Instrumental stem by subtracting the isolated Vocals directly from the original audio in the time domain ($I = A - V$). This guarantees that summing the separated tracks back together yields the exact original waveform, with zero phase cancellation.
* **Lossless Pipeline**: Preserves input sample rates and bit depths. Converts and exports in lossless WAV, FLAC, or high-quality MP3 formats.
* **Chunk-Based Sliding Window**: Automatically splits long-form audio files into overlapping sections, running inference chunk-by-chunk and stitching them using an Overlap-Add (OLA) cross-fade window to prevent clicking artifacts and system memory (RAM/VRAM) crashes.
* **Automated Hardware Routing**: Probes your hardware on startup and automatically routes operations through NVIDIA CUDA if an eligible GPU is present, falling back to CPU mode otherwise.

---

## Hardware Requirements

| Resource | Minimum (CPU Fallback) | Recommended (GPU Accelerated) |
| :--- | :--- | :--- |
| **Processor** | Intel Core i5 / AMD Ryzen 5 (4+ Cores) | Intel Core i7 / AMD Ryzen 7 or better |
| **System RAM**| 16 GB | 32 GB |
| **Graphics** | Intel Iris Xe / AMD Integrated | NVIDIA RTX 3060 / 4060 or better (>= 8GB VRAM) |
| **Storage** | 10 GB free space (SSD) | 20 GB free space on SSD (weights + caches) |
| **OS** | Windows 10 / 11 (64-bit) | Windows 10 / 11 (64-bit) |

---

## Installation & Setup

1. **Install Python**: Make sure you have **Python 3.10** installed. You can download it from [python.org](https://www.python.org/downloads/).
   > [!IMPORTANT]
   > During installation, make sure to check the box that says **"Add Python to PATH"**.
2. **Run Installer**: Double-click **`install.bat`** in the project folder.
   * This script will automatically check your hardware capabilities.
   * If missing from your system, it will download portable Windows versions of **FFmpeg** and **Node.js** and set them up locally.
   * It will create a Python virtual environment (`venv`) and install PyTorch, ONNX Runtime, and audio libraries.
   * It will download and build the Next.js React frontend.
3. **Download Model Weights**: The application is configured to automatically download the necessary model weights (e.g. BS-RoFormer, MDX-Net ONNX, HT-Demucs) from Hugging Face on its very first run and cache them in the local `backend/models/` directory.

---

## Usage Guide

1. **Start the Application**: Double-click **`start_app.bat`**.
   * This launches the FastAPI backend and hosts the Next.js static app.
   * Once the server is online, your default web browser will open automatically to **`http://localhost:8000`**.
2. **Ingest Audio**: Drag and drop your audio track (.wav, .mp3, .flac, .m4a, .aac, .ogg) into the upload dropzone.
3. **Adjust Configurations (Optional)**:
   * Select your **Outputs Folder** and **Cache Folder** in the settings section.
   * Select your **Quality Mode**:
     * **Fast**: Runs a single MDX-Net model (fastest, lightweight).
     * **High Quality**: Runs BS-RoFormer and MDX-Net, combining them.
     * **Maximum Quality** (Default): Runs the triple-ensemble (BS-RoFormer + MDX-Net + HT-Demucs v4) for the absolute cleanest results.
   * Select your **Export Format** (WAV, FLAC, or MP3).
4. **Trigger Processing**: Click **`Start Separation`**. Monitor the timeline steps and console log outputs in real-time. You can hit **`Cancel`** at any point to stop processing.
5. **Listen & Download**: Play the isolated Vocals and Instrumental stems inside the visual waveform mixer. You can toggle solo modes to hear individual stems in sync or download them directly to your disk.
