"use client";

import React, { useEffect, useRef, useState } from "react";
import { useAppStore } from "@/store/useAppStore";
import { Play, Pause, Download, Volume2, Mic, Music, Disc, RotateCcw } from "lucide-react";
import WaveSurfer from "wavesurfer.js";

export default function Player() {
  const { job, file } = useAppStore();
  
  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);
  
  // Solo modes: "vocals" | "instrumental" | "both"
  const [mixMode, setMixMode] = useState<"vocals" | "instrumental" | "both">("both");
  
  // WaveSurfer references
  const vocalsContainerRef = useRef<HTMLDivElement>(null);
  const instContainerRef = useRef<HTMLDivElement>(null);
  
  const vocalsWs = useRef<WaveSurfer | null>(null);
  const instWs = useRef<WaveSurfer | null>(null);
  const isSeeking = useRef(false);

  useEffect(() => {
    if (!job || job.status !== "completed" || !job.vocals_path || !job.instrumental_path) return;

    // Build API download URLs
    const vocalsUrl = `/api/download?file_path=${encodeURIComponent(job.vocals_path)}`;
    const instUrl = `/api/download?file_path=${encodeURIComponent(job.instrumental_path)}`;

    // Create WaveSurfer instances
    const vocalsWsInstance = WaveSurfer.create({
      container: vocalsContainerRef.current!,
      waveColor: "#a78bfa", // violet-400
      progressColor: "#8b5cf6", // violet-500
      cursorColor: "#c084fc",
      cursorWidth: 2,
      height: 60,
      barWidth: 2,
      barGap: 1.5,
      barRadius: 2,
      normalize: true,
    });

    const instWsInstance = WaveSurfer.create({
      container: instContainerRef.current!,
      waveColor: "#818cf8", // indigo-400
      progressColor: "#6366f1", // indigo-500
      cursorColor: "#818cf8",
      cursorWidth: 2,
      height: 60,
      barWidth: 2,
      barGap: 1.5,
      barRadius: 2,
      normalize: true,
    });

    // Load URLs
    vocalsWsInstance.load(vocalsUrl);
    instWsInstance.load(instUrl);

    vocalsWs.current = vocalsWsInstance;
    instWs.current = instWsInstance;

    // Sync seeker movements
    vocalsWsInstance.on("interaction", () => {
      if (!isSeeking.current) {
        isSeeking.current = true;
        const progress = vocalsWsInstance.getCurrentTime() / vocalsWsInstance.getDuration();
        instWsInstance.setTime(progress * instWsInstance.getDuration());
        isSeeking.current = false;
      }
    });

    instWsInstance.on("interaction", () => {
      if (!isSeeking.current) {
        isSeeking.current = true;
        const progress = instWsInstance.getCurrentTime() / instWsInstance.getDuration();
        vocalsWsInstance.setTime(progress * vocalsWsInstance.getDuration());
        isSeeking.current = false;
      }
    });

    // Track audio time readouts
    vocalsWsInstance.on("timeupdate", (time) => {
      setCurrentTime(time);
    });

    vocalsWsInstance.on("ready", (dur) => {
      setDuration(dur);
    });

    // Cleanup on unmount
    return () => {
      vocalsWsInstance.destroy();
      instWsInstance.destroy();
    };
  }, [job]);

  // Adjust volumes based on mix solo mode
  useEffect(() => {
    if (!vocalsWs.current || !instWs.current) return;
    
    if (mixMode === "vocals") {
      vocalsWs.current.setVolume(1.0);
      instWs.current.setVolume(0.0);
    } else if (mixMode === "instrumental") {
      vocalsWs.current.setVolume(0.0);
      instWs.current.setVolume(1.0);
    } else {
      vocalsWs.current.setVolume(1.0);
      instWs.current.setVolume(1.0);
    }
  }, [mixMode]);

  if (!job || job.status !== "completed" || !job.vocals_path || !job.instrumental_path) return null;

  const handlePlayPause = () => {
    if (!vocalsWs.current || !instWs.current) return;
    
    if (isPlaying) {
      vocalsWs.current.pause();
      instWs.current.pause();
    } else {
      vocalsWs.current.play();
      instWs.current.play();
    }
    setIsPlaying(!isPlaying);
  };

  const handleStop = () => {
    if (!vocalsWs.current || !instWs.current) return;
    vocalsWs.current.stop();
    instWs.current.stop();
    setIsPlaying(false);
    setCurrentTime(0);
  };

  const formatTime = (time: number) => {
    const min = Math.floor(time / 60);
    const sec = Math.floor(time % 60);
    return `${min}:${sec < 10 ? "0" : ""}${sec}`;
  };

  const vocalsDownloadUrl = `/api/download?file_path=${encodeURIComponent(job.vocals_path)}`;
  const instDownloadUrl = `/api/download?file_path=${encodeURIComponent(job.instrumental_path)}`;

  return (
    <div className="w-full rounded-xl border border-zinc-800 bg-surface/20 p-6 glass-panel flex flex-col gap-6">
      
      {/* 1. Results Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-zinc-800/50 pb-4">
        <div className="flex items-center gap-3">
          <div className="p-3 bg-emerald-500/10 rounded-lg text-emerald-400">
            <Disc className="w-6 h-6 animate-[spin_8s_linear_infinite]" />
          </div>
          <div>
            <h3 className="font-bold text-zinc-100 text-lg">Separation Results</h3>
            <p className="text-xs text-zinc-500 mt-0.5">
              Lossless extraction complete. Files are saved in your Outputs folder.
            </p>
          </div>
        </div>
        
        {/* Output format specs */}
        {file && (
          <div className="flex gap-4 text-xs text-zinc-500">
            <div className="flex flex-col">
              <span className="uppercase text-[9px] tracking-wider text-zinc-600">Sample Rate</span>
              <span className="font-semibold text-zinc-300 mt-0.5">{file.sample_rate_hz.toLocaleString()} Hz</span>
            </div>
            <div className="flex flex-col">
              <span className="uppercase text-[9px] tracking-wider text-zinc-600">Bit Depth</span>
              <span className="font-semibold text-zinc-300 mt-0.5">{file.bit_depth_bits}-bit PCM</span>
            </div>
            <div className="flex flex-col">
              <span className="uppercase text-[9px] tracking-wider text-zinc-600">Format</span>
              <span className="font-semibold text-zinc-300 mt-0.5">{job.output_format.toUpperCase()}</span>
            </div>
          </div>
        )}
      </div>

      {/* 2. Synced Waveforms */}
      <div className="flex flex-col gap-5">
        
        {/* Vocals Waveform */}
        <div className="flex flex-col gap-1.5">
          <div className="flex justify-between items-center px-1">
            <span className="text-xs font-semibold text-zinc-300 flex items-center gap-1.5">
              <Mic className="w-3.5 h-3.5 text-brand" />
              Vocals Stem
            </span>
            <a
              href={vocalsDownloadUrl}
              className="flex items-center gap-1.5 text-xs text-brand hover:text-brand-light transition-all font-medium"
            >
              <Download className="w-3.5 h-3.5" />
              Download Vocals
            </a>
          </div>
          <div className="bg-zinc-950/40 rounded-lg p-3 border border-zinc-900/50">
            <div ref={vocalsContainerRef} className="w-full" />
          </div>
        </div>

        {/* Instrumental Waveform */}
        <div className="flex flex-col gap-1.5">
          <div className="flex justify-between items-center px-1">
            <span className="text-xs font-semibold text-zinc-300 flex items-center gap-1.5">
              <Music className="w-3.5 h-3.5 text-indigo-400" />
              Instrumental Stem
            </span>
            <a
              href={instDownloadUrl}
              className="flex items-center gap-1.5 text-xs text-indigo-400 hover:text-indigo-300 transition-all font-medium"
            >
              <Download className="w-3.5 h-3.5" />
              Download Instrumental
            </a>
          </div>
          <div className="bg-zinc-950/40 rounded-lg p-3 border border-zinc-900/50">
            <div ref={instContainerRef} className="w-full" />
          </div>
        </div>

      </div>

      {/* 3. Audio Controls Footer */}
      <div className="flex flex-col md:flex-row items-center justify-between gap-4 border-t border-zinc-800/30 pt-4 mt-2">
        
        {/* Mixer Solo Buttons */}
        <div className="flex bg-zinc-900 border border-zinc-800 p-0.5 rounded-lg">
          <button
            onClick={() => setMixMode("vocals")}
            className={`py-1.5 px-3 text-xs font-medium rounded-md transition-all ${
              mixMode === "vocals"
                ? "bg-brand text-zinc-100"
                : "text-zinc-400 hover:text-zinc-200"
            }`}
          >
            Solo Vocals
          </button>
          <button
            onClick={() => setMixMode("instrumental")}
            className={`py-1.5 px-3 text-xs font-medium rounded-md transition-all ${
              mixMode === "instrumental"
                ? "bg-indigo-600 text-zinc-100"
                : "text-zinc-400 hover:text-zinc-200"
            }`}
          >
            Solo Instrumental
          </button>
          <button
            onClick={() => setMixMode("both")}
            className={`py-1.5 px-3 text-xs font-medium rounded-md transition-all ${
              mixMode === "both"
                ? "bg-zinc-800 text-zinc-200"
                : "text-zinc-400 hover:text-zinc-200"
            }`}
          >
            Full Mix
          </button>
        </div>

        {/* Central Playback Controls */}
        <div className="flex items-center gap-3">
          <button
            onClick={handleStop}
            className="p-2.5 rounded-lg bg-zinc-900 hover:bg-zinc-800 border border-zinc-800 text-zinc-400 hover:text-zinc-200 transition-all"
            title="Stop Playback"
          >
            <RotateCcw className="w-4 h-4" />
          </button>
          <button
            onClick={handlePlayPause}
            className="flex items-center gap-2 py-2.5 px-5 bg-brand hover:bg-brand-light text-zinc-100 font-bold rounded-lg transition-all active:scale-[0.98] text-sm"
          >
            {isPlaying ? <Pause className="w-4 h-4 fill-zinc-100" /> : <Play className="w-4 h-4 fill-zinc-100" />}
            {isPlaying ? "Pause" : "Play Mix"}
          </button>
        </div>

        {/* Playback Time Reader */}
        <div className="text-sm font-semibold text-zinc-400 select-none">
          {formatTime(currentTime)} / <span className="text-zinc-600">{formatTime(duration)}</span>
        </div>

      </div>

    </div>
  );
}
