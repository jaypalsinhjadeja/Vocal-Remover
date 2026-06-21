"use client";

import React, { useState, useCallback } from "react";
import { useAppStore } from "@/store/useAppStore";
import { Upload, Music, CheckCircle2, Loader2, AlertCircle } from "lucide-react";
import axios from "axios";

export default function Dropzone() {
  const { file, setUploadedFile, isUploading, setIsUploading, uploadProgress, setUploadProgress } = useAppStore();
  const [error, setError] = useState<string | null>(null);
  const [isDragActive, setIsDragActive] = useState(false);

  const formatBytes = (bytes: number): string => {
    if (bytes === 0) return "0 Bytes";
    const k = 1024;
    const sizes = ["Bytes", "KB", "MB", "GB"];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + " " + sizes[i];
  };

  const formatDuration = (seconds: number): string => {
    const min = Math.floor(seconds / 60);
    const sec = Math.round(seconds % 60);
    return `${min}:${sec < 10 ? "0" : ""}${sec}`;
  };

  const handleUpload = async (rawFile: File) => {
    // Validate file extensions
    const allowedExtensions = [".mp3", ".wav", ".flac", ".m4a", ".aac", ".ogg"];
    const fileExtension = rawFile.name.substring(rawFile.name.lastIndexOf(".")).toLowerCase();
    
    if (!allowedExtensions.includes(fileExtension)) {
      setError(`Unsupported file format. Please select one of: ${allowedExtensions.join(", ")}`);
      return;
    }

    setError(null);
    setIsUploading(true);
    setUploadProgress(0);

    const formData = new FormData();
    formData.append("file", rawFile);

    try {
      const res = await axios.post("/api/upload", formData, {
        onUploadProgress: (progressEvent) => {
          if (progressEvent.total) {
            const pct = Math.round((progressEvent.loaded * 100) / progressEvent.total);
            setUploadProgress(pct);
          }
        },
      });
      setUploadedFile(res.data);
    } catch (err: any) {
      console.error(err);
      setError(err.response?.data?.detail || "Failed to upload audio file. Check if local backend is running.");
    } finally {
      setIsUploading(false);
    }
  };

  const onDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragActive(true);
  }, []);

  const onDragLeave = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragActive(false);
  }, []);

  const onDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleUpload(e.dataTransfer.files[0]);
    }
  }, []);

  const onFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      handleUpload(e.target.files[0]);
    }
  };

  return (
    <div className="w-full flex flex-col gap-4">
      {/* Drop zone box */}
      <div
        onDragOver={onDragOver}
        onDragLeave={onDragLeave}
        onDrop={onDrop}
        className={`w-full h-56 rounded-xl border-2 border-dashed flex flex-col items-center justify-center p-6 transition-all relative overflow-hidden glass-panel ${
          isDragActive 
            ? "border-brand bg-brand/5 scale-[1.01]" 
            : file 
              ? "border-emerald-500/50 bg-emerald-500/5" 
              : "border-zinc-800 hover:border-zinc-700 bg-surface/30"
        }`}
      >
        <input
          type="file"
          id="audio-upload"
          className="absolute inset-0 w-full h-full opacity-0 cursor-pointer disabled:cursor-not-allowed"
          onChange={onFileChange}
          disabled={isUploading}
          accept=".mp3,.wav,.flac,.m4a,.aac,.ogg"
        />

        {isUploading ? (
          <div className="flex flex-col items-center gap-3 w-3/4">
            <Loader2 className="w-10 h-10 text-brand animate-spin" />
            <p className="text-zinc-300 font-medium">Uploading file locally...</p>
            <div className="w-full bg-zinc-800 h-2 rounded-full overflow-hidden mt-2">
              <div 
                className="bg-brand h-full rounded-full transition-all duration-300"
                style={{ width: `${uploadProgress}%` }}
              />
            </div>
            <span className="text-xs text-zinc-500">{uploadProgress}% uploaded</span>
          </div>
        ) : file ? (
          <div className="flex flex-col items-center gap-3 text-center">
            <CheckCircle2 className="w-12 h-12 text-emerald-500" />
            <div>
              <p className="text-emerald-400 font-medium text-lg max-w-lg truncate">
                {file.original_filename}
              </p>
              <p className="text-xs text-zinc-500 mt-1">
                Drag or click to choose a different audio file
              </p>
            </div>
          </div>
        ) : (
          <div className="flex flex-col items-center gap-3 text-center">
            <Upload className="w-12 h-12 text-zinc-500 group-hover:text-brand" />
            <div>
              <p className="text-zinc-200 font-medium text-lg">
                Drag and drop your audio track
              </p>
              <p className="text-sm text-zinc-500 mt-1">
                Supports WAV, MP3, FLAC, M4A, AAC, OGG
              </p>
            </div>
          </div>
        )}
      </div>

      {/* Error alert */}
      {error && (
        <div className="flex items-center gap-3 p-4 bg-red-500/10 border border-red-500/30 rounded-lg text-red-400 text-sm">
          <AlertCircle className="w-5 h-5 shrink-0" />
          <p>{error}</p>
        </div>
      )}

      {/* Metadata card */}
      {file && !isUploading && (
        <div className="w-full grid grid-cols-2 md:grid-cols-6 gap-4 p-4 rounded-xl border border-zinc-800 bg-surface/20 glass-panel">
          <div className="flex flex-col">
            <span className="text-[10px] uppercase text-zinc-500 tracking-wider">Format</span>
            <span className="font-semibold text-zinc-200 mt-1">{file.format}</span>
          </div>
          <div className="flex flex-col">
            <span className="text-[10px] uppercase text-zinc-500 tracking-wider">Size</span>
            <span className="font-semibold text-zinc-200 mt-1">{formatBytes(file.file_size_bytes)}</span>
          </div>
          <div className="flex flex-col">
            <span className="text-[10px] uppercase text-zinc-500 tracking-wider">Duration</span>
            <span className="font-semibold text-zinc-200 mt-1">{formatDuration(file.duration_seconds)}</span>
          </div>
          <div className="flex flex-col">
            <span className="text-[10px] uppercase text-zinc-500 tracking-wider">Channels</span>
            <span className="font-semibold text-zinc-200 mt-1">
              {file.channels === 1 ? "Mono (1ch)" : file.channels === 2 ? "Stereo (2ch)" : `${file.channels}ch`}
            </span>
          </div>
          <div className="flex flex-col">
            <span className="text-[10px] uppercase text-zinc-500 tracking-wider">Sample Rate</span>
            <span className="font-semibold text-zinc-200 mt-1">{file.sample_rate_hz.toLocaleString()} Hz</span>
          </div>
          <div className="flex flex-col">
            <span className="text-[10px] uppercase text-zinc-500 tracking-wider">Bit Depth</span>
            <span className="font-semibold text-zinc-200 mt-1">{file.bit_depth_bits}-bit</span>
          </div>
        </div>
      )}
    </div>
  );
}
