"use client";

import React, { useState, useEffect } from "react";
import { useAppStore } from "@/store/useAppStore";
import { Settings, Play, Square, Save, FolderOpen, Sliders } from "lucide-react";

export default function Controls() {
  const { 
    file, 
    config, 
    job, 
    startSeparation, 
    cancelSeparation, 
    updateConfig, 
    fetchConfig,
    isUploading 
  } = useAppStore();

  const [quality, setQuality] = useState("max");
  const [format, setFormat] = useState("wav");
  
  // Settings paths
  const [outputDir, setOutputDir] = useState("");
  const [cacheDir, setCacheDir] = useState("");
  const [isSaving, setIsSaving] = useState(false);

  useEffect(() => {
    fetchConfig();
  }, [fetchConfig]);

  useEffect(() => {
    if (config) {
      setOutputDir(config.output_dir);
      setCacheDir(config.cache_dir);
    }
  }, [config]);

  const handleSaveConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSaving(true);
    await updateConfig(outputDir, cacheDir);
    setIsSaving(false);
  };

  const handleStart = async () => {
    if (!file) return;
    await startSeparation(quality, format);
  };

  const isJobRunning = !!(job && ["preparing", "running", "ensembling", "exporting"].includes(job.status));
  const isButtonDisabled = !file || isUploading || isJobRunning;

  return (
    <div className="w-full grid grid-cols-1 lg:grid-cols-3 gap-6">
      
      {/* 1. Quality & Format Card */}
      <div className="rounded-xl border border-zinc-800 bg-surface/30 p-5 glass-panel flex flex-col gap-4">
        <div className="flex items-center gap-2 text-brand">
          <Sliders className="w-5 h-5" />
          <h2 className="font-semibold text-zinc-100">Separation Parameters</h2>
        </div>
        
        {/* Quality Mode */}
        <div className="flex flex-col gap-2">
          <label className="text-xs text-zinc-400">Quality Mode</label>
          <div className="grid grid-cols-3 gap-2 bg-background p-1 rounded-lg border border-zinc-800">
            <button
              onClick={() => setQuality("fast")}
              disabled={isJobRunning}
              className={`py-2 px-3 text-xs rounded-md transition-all font-medium ${
                quality === "fast" 
                  ? "bg-brand text-zinc-100 shadow" 
                  : "text-zinc-400 hover:text-zinc-200"
              }`}
            >
              Fast
            </button>
            <button
              onClick={() => setQuality("high")}
              disabled={isJobRunning}
              className={`py-2 px-3 text-xs rounded-md transition-all font-medium ${
                quality === "high" 
                  ? "bg-brand text-zinc-100 shadow" 
                  : "text-zinc-400 hover:text-zinc-200"
              }`}
            >
              High
            </button>
            <button
              onClick={() => setQuality("max")}
              disabled={isJobRunning}
              className={`py-2 px-3 text-xs rounded-md transition-all font-medium ${
                quality === "max" 
                  ? "bg-brand text-zinc-100 shadow" 
                  : "text-zinc-400 hover:text-zinc-200"
              }`}
            >
              Maximum
            </button>
          </div>
        </div>

        {/* Output Format */}
        <div className="flex flex-col gap-2">
          <label className="text-xs text-zinc-400">Export Format</label>
          <div className="grid grid-cols-3 gap-2 bg-background p-1 rounded-lg border border-zinc-800">
            {["WAV", "FLAC", "MP3"].map((fmt) => (
              <button
                key={fmt}
                onClick={() => setFormat(fmt.toLowerCase())}
                disabled={isJobRunning}
                className={`py-2 px-3 text-xs rounded-md transition-all font-medium ${
                  format === fmt.toLowerCase()
                    ? "bg-brand text-zinc-100 shadow"
                    : "text-zinc-400 hover:text-zinc-200"
                }`}
              >
                {fmt}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* 2. Path Configurations Card */}
      <form onSubmit={handleSaveConfig} className="rounded-xl border border-zinc-800 bg-surface/30 p-5 glass-panel flex flex-col gap-4 lg:col-span-2 justify-between">
        <div className="flex flex-col gap-4">
          <div className="flex items-center gap-2 text-brand">
            <Settings className="w-5 h-5" />
            <h2 className="font-semibold text-zinc-100">Folder Configurations</h2>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {/* Output Path */}
            <div className="flex flex-col gap-2">
              <label className="text-xs text-zinc-400">Outputs Folder</label>
              <input
                type="text"
                value={outputDir}
                onChange={(e) => setOutputDir(e.target.value)}
                disabled={isJobRunning}
                className="w-full text-xs bg-background/50 border border-zinc-800 rounded-lg p-2.5 text-zinc-200 focus:outline-none focus:border-brand transition-all"
                placeholder="Path to save outputs"
              />
            </div>
            {/* Cache Path */}
            <div className="flex flex-col gap-2">
              <label className="text-xs text-zinc-400">Temporary Cache Folder</label>
              <input
                type="text"
                value={cacheDir}
                onChange={(e) => setCacheDir(e.target.value)}
                disabled={isJobRunning}
                className="w-full text-xs bg-background/50 border border-zinc-800 rounded-lg p-2.5 text-zinc-200 focus:outline-none focus:border-brand transition-all"
                placeholder="Path to cache temporary files"
              />
            </div>
          </div>
        </div>

        <div className="flex justify-end gap-2 mt-4 lg:mt-0">
          <button
            type="submit"
            disabled={isJobRunning || isSaving}
            className="flex items-center gap-2 px-4 py-2.5 bg-zinc-800 hover:bg-zinc-700 text-zinc-200 text-xs font-semibold rounded-lg border border-zinc-700 disabled:opacity-50 transition-all"
          >
            {isSaving ? "Saving..." : "Save Folder Configs"}
            <Save className="w-4 h-4" />
          </button>
        </div>
      </form>

      {/* 3. Action Control Card (Full width on grid bottom) */}
      <div className="col-span-1 lg:col-span-3 flex justify-center py-2">
        {isJobRunning ? (
          <button
            onClick={cancelSeparation}
            className="flex items-center justify-center gap-3 w-full max-w-xs px-6 py-4 bg-red-600 hover:bg-red-500 text-zinc-100 font-bold rounded-xl shadow-lg shadow-red-600/10 hover:shadow-red-500/20 active:scale-[0.98] border border-red-500 transition-all text-sm"
          >
            <Square className="w-5 h-5 fill-zinc-100" />
            Cancel Separation
          </button>
        ) : (
          <button
            onClick={handleStart}
            disabled={isButtonDisabled}
            className="flex items-center justify-center gap-3 w-full max-w-xs px-6 py-4 bg-gradient-to-r from-brand to-indigo-600 hover:from-brand-light hover:to-indigo-500 text-zinc-100 font-bold rounded-xl shadow-lg shadow-brand/10 hover:shadow-brand/20 active:scale-[0.98] disabled:opacity-40 disabled:pointer-events-none transition-all text-sm"
          >
            <Play className="w-5 h-5 fill-zinc-100" />
            Start Separation
          </button>
        )}
      </div>

    </div>
  );
}
