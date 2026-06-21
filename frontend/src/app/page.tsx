"use client";

import React, { useEffect } from "react";
import { useAppStore } from "@/store/useAppStore";
import { Cpu, Layers, Disc, HelpCircle, AlertTriangle, Download, Loader2, CheckCircle2, XCircle } from "lucide-react";
import Dropzone from "@/components/Dropzone";
import Controls from "@/components/Controls";
import Progress from "@/components/Progress";
import LogViewer from "@/components/LogViewer";
import Player from "@/components/Player";

export default function Home() {
  const { 
    hardware, 
    fetchHardware, 
    fetchConfig, 
    setJob,
    modelsReport,
    fetchModelsReport,
    downloadModels
  } = useAppStore();

  // Load backend capabilities and connect WebSocket updates
  useEffect(() => {
    fetchHardware();
    fetchConfig();
    fetchModelsReport();

    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const host = window.location.host;
    const socket = new WebSocket(`${protocol}//${host}/api/ws/progress`);

    socket.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        setJob(data);
      } catch (err) {
        console.error("Error parsing progress JSON:", err);
      }
    };

    socket.onerror = (err) => {
      console.error("Progress WebSocket error:", err);
    };

    return () => {
      socket.close();
    };
  }, [fetchHardware, fetchConfig, setJob, fetchModelsReport]);

  // Poll models report while active downloading is running
  useEffect(() => {
    let interval: NodeJS.Timeout;
    if (modelsReport?.is_downloading) {
      interval = setInterval(() => {
        fetchModelsReport();
      }, 2500);
    }
    return () => {
      if (interval) clearInterval(interval);
    };
  }, [modelsReport?.is_downloading, fetchModelsReport]);

  return (
    <main className="min-h-screen p-4 md:p-8 flex flex-col items-center">
      <div className="w-full max-w-5xl flex flex-col gap-6">
        
        {/* Header Section */}
        <header className="w-full flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-zinc-800/80 pb-5">
          <div className="flex items-center gap-3">
            <div className="p-2.5 bg-brand/10 border border-brand/20 rounded-xl text-brand">
              <Layers className="w-7 h-7" />
            </div>
            <div>
              <h1 className="text-xl md:text-2xl font-bold tracking-tight text-zinc-100">
                Ultimate Local AI Vocal Remover
              </h1>
              <p className="text-xs text-zinc-500 mt-0.5">
                Professional-grade audio stem source separation on your local machine.
              </p>
            </div>
          </div>

          {/* Active Hardware Chip */}
          {hardware && (
            <div className="flex items-center gap-2 px-3 py-1.5 rounded-full border border-zinc-800 bg-surface/40 text-[11px] font-semibold text-zinc-400 max-w-xs self-start md:self-auto select-none">
              <Cpu className="w-3.5 h-3.5 text-brand" />
              <span>
                {hardware.device === "cuda" 
                  ? `GPU Active: ${hardware.gpu_name} (${hardware.vram_gb}GB VRAM)` 
                  : "Device: CPU Fallback (Slow)"}
              </span>
            </div>
          )}
        </header>

        {/* Model Status Section */}
        {modelsReport && !modelsReport.all_present && (
          <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-5 glass-panel flex flex-col gap-4">
            <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4">
              <div className="flex items-start gap-2.5 text-amber-500">
                <AlertTriangle className="w-5 h-5 mt-0.5 shrink-0" />
                <div>
                  <h2 className="font-bold text-zinc-100 text-sm">Missing Required AI Model Weights</h2>
                  <p className="text-xs text-zinc-400 mt-0.5 max-w-2xl">
                    Separation tasks will fail if you run a quality mode whose required model files are not present in the models directory.
                  </p>
                </div>
              </div>
              
              {!modelsReport.is_downloading ? (
                <button
                  onClick={downloadModels}
                  className="flex items-center gap-2 px-4 py-2 bg-amber-600 hover:bg-amber-500 text-zinc-100 text-xs font-bold rounded-lg border border-amber-500 shadow-md shadow-amber-900/20 transition-all cursor-pointer whitespace-nowrap active:scale-[0.98] self-start"
                >
                  <Download className="w-4 h-4" />
                  Download Missing Weights
                </button>
              ) : (
                <div className="flex items-center gap-2 px-3 py-1.5 bg-amber-950/40 text-amber-400 text-xs font-semibold rounded-lg border border-amber-900/40 whitespace-nowrap self-start">
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  Downloading in Background...
                </div>
              )}
            </div>

            {modelsReport.is_downloading && modelsReport.download_progress && (
              <div className="bg-black/30 border border-amber-900/20 rounded-lg p-2.5 text-[11px] font-mono text-amber-400/90 flex items-center gap-2">
                <span className="w-2 h-2 rounded-full bg-amber-500 animate-ping shrink-0" />
                <span>{modelsReport.download_progress}</span>
              </div>
            )}

            <div className="border-t border-zinc-800/80 pt-4 flex flex-col gap-3">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between text-[10px] text-zinc-500 font-mono gap-1">
                <span>Models folder path:</span>
                <span className="text-zinc-400 select-all break-all">{modelsReport.models_dir}</span>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                {modelsReport.models.map((model: any, index: number) => (
                  <div key={index} className="bg-black/20 border border-zinc-800/65 rounded-lg p-3.5 flex flex-col gap-3">
                    <div className="flex items-start justify-between gap-2 border-b border-zinc-800/40 pb-2">
                      <div>
                        <h3 className="text-xs font-semibold text-zinc-200">{model.name}</h3>
                        <p className="text-[10px] text-zinc-500 mt-0.5">Quality: {model.quality}</p>
                      </div>
                      {model.present ? (
                        <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" />
                      ) : (
                        <XCircle className="w-4 h-4 text-red-500 shrink-0" />
                      )}
                    </div>
                    
                    <div className="flex flex-col gap-1.5 text-[10px] font-mono bg-black/10 p-2.5 rounded border border-zinc-900/50">
                      {model.files.map((file: any, fIdx: number) => (
                        <div key={fIdx} className="flex items-center justify-between gap-2">
                          <span className="text-zinc-400 truncate max-w-[130px] sm:max-w-none" title={file.filename}>
                            {file.filename}
                          </span>
                          {file.exists ? (
                            <span className="text-emerald-500 font-semibold">OK</span>
                          ) : (
                            <span className="text-red-500 font-semibold">MISSING</span>
                          )}
                        </div>
                      ))}
                    </div>
                    
                    <div className="text-[9px] text-zinc-500 pt-1">
                      Source: <span className="text-zinc-400">{model.download_source}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* Dashboard Grid */}
        <section className="flex flex-col gap-6">
          {/* File Upload Dropzone */}
          <Dropzone />

          {/* Settings & Processing Controls */}
          <Controls />

          {/* Separation Progress Status */}
          <Progress />

          {/* Audio Playback Outputs */}
          <Player />

          {/* Terminal Console Logs */}
          <LogViewer />
        </section>

        {/* Footer info */}
        <footer className="w-full flex items-center justify-center gap-1.5 text-[10px] text-zinc-600 mt-6 border-t border-zinc-850 pt-4 font-medium">
          <HelpCircle className="w-3.5 h-3.5" />
          <span>Local client-server monorepo. Built for personal, offline-first execution.</span>
        </footer>

      </div>
    </main>
  );
}
