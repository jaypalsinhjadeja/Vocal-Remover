import { create } from "zustand";
import axios from "axios";

// API endpoints are relative to host in local-first deployment
const API_BASE = ""; 

export interface HardwareInfo {
  device: string;
  gpu_name: string | null;
  vram_gb: number | null;
  onnx_provider: string;
  has_cuda: boolean;
}

export interface AppConfig {
  output_dir: string;
  cache_dir: string;
  models_dir: string;
  default_format: string;
  default_quality: string;
}

export interface UploadedFile {
  cached_filename: string;
  original_filename: string;
  file_size_bytes: number;
  duration_seconds: number;
  sample_rate_hz: number;
  bit_depth_bits: number;
  channels: number;
  format: string;
}

export interface SeparationJob {
  job_id: string;
  file_name: string;
  quality: string;
  output_format: string;
  status: "preparing" | "running" | "ensembling" | "exporting" | "completed" | "failed" | "cancelled" | "idle";
  progress: number;
  step: string;
  eta: string;
  error: string | null;
  vocals_path: string | null;
  instrumental_path: string | null;
}

interface AppState {
  hardware: HardwareInfo | null;
  config: AppConfig | null;
  file: UploadedFile | null;
  job: SeparationJob | null;
  logs: string[];
  isUploading: boolean;
  uploadProgress: number;
  modelsReport: any | null;
  
  // Actions
  fetchHardware: () => Promise<void>;
  fetchConfig: () => Promise<void>;
  fetchModelsReport: () => Promise<void>;
  downloadModels: () => Promise<boolean>;
  updateConfig: (outputDir: string, cacheDir: string) => Promise<boolean>;
  setUploadedFile: (file: UploadedFile | null) => void;
  setJob: (job: SeparationJob | null) => void;
  addLog: (log: string) => void;
  clearLogs: () => void;
  setIsUploading: (uploading: boolean) => void;
  setUploadProgress: (progress: number) => void;
  
  startSeparation: (quality: string, format: string) => Promise<boolean>;
  cancelSeparation: () => Promise<boolean>;
  pollActiveJob: () => Promise<void>;
}

export const useAppStore = create<AppState>((set, get) => ({
  hardware: null,
  config: null,
  file: null,
  job: null,
  logs: [],
  isUploading: false,
  uploadProgress: 0,
  modelsReport: null,

  fetchHardware: async () => {
    try {
      const res = await axios.get(`${API_BASE}/api/hardware`);
      set({ hardware: res.data });
    } catch (err) {
      console.error("Failed to fetch hardware:", err);
    }
  },

  fetchConfig: async () => {
    try {
      const res = await axios.get(`${API_BASE}/api/config`);
      set({ config: res.data });
    } catch (err) {
      console.error("Failed to fetch config:", err);
    }
  },

  fetchModelsReport: async () => {
    try {
      const res = await axios.get(`${API_BASE}/api/models`);
      set({ modelsReport: res.data });
    } catch (err) {
      console.error("Failed to fetch models report:", err);
    }
  },

  downloadModels: async () => {
    try {
      const res = await axios.post(`${API_BASE}/api/models/download`);
      if (res.status === 200) {
        set((state) => {
          if (state.modelsReport) {
            return {
              modelsReport: {
                ...state.modelsReport,
                is_downloading: true
              }
            };
          }
          return {};
        });
        return true;
      }
      return false;
    } catch (err) {
      console.error("Failed to download models:", err);
      return false;
    }
  },

  updateConfig: async (outputDir: string, cacheDir: string) => {
    try {
      const res = await axios.post(`${API_BASE}/api/config`, {
        output_dir: outputDir,
        cache_dir: cacheDir
      });
      set({ config: res.data });
      return true;
    } catch (err: any) {
      console.error("Failed to update config:", err);
      alert(err.response?.data?.detail || "Failed to update directories");
      return false;
    }
  },

  setUploadedFile: (file) => set({ file }),
  
  setJob: (job) => set({ job }),
  
  addLog: (log) => set((state) => ({ logs: [...state.logs, log] })),
  
  clearLogs: () => set({ logs: [] }),
  
  setIsUploading: (isUploading) => set({ isUploading }),
  
  setUploadProgress: (uploadProgress) => set({ uploadProgress }),

  startSeparation: async (quality: string, format: string) => {
    const file = get().file;
    if (!file) return false;
    
    get().clearLogs();
    
    try {
      const formData = new FormData();
      formData.append("cached_filename", file.cached_filename);
      formData.append("original_filename", file.original_filename);
      formData.append("quality", quality);
      formData.append("output_format", format);
      
      const res = await axios.post(`${API_BASE}/api/separate`, formData);
      return res.status === 200;
    } catch (err: any) {
      console.error("Failed to start separation:", err);
      alert(err.response?.data?.detail || "Failed to start separation");
      return false;
    }
  },

  cancelSeparation: async () => {
    try {
      const res = await axios.post(`${API_BASE}/api/cancel`);
      return res.status === 200;
    } catch (err) {
      console.error("Failed to cancel separation:", err);
      return false;
    }
  },

  pollActiveJob: async () => {
    try {
      const res = await axios.get(`${API_BASE}/api/job`);
      set({ job: res.data });
    } catch (err) {
      console.error("Failed to poll active job:", err);
    }
  }
}));
