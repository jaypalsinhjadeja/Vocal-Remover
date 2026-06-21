"use client";

import React from "react";
import { useAppStore } from "@/store/useAppStore";
import { Check, Loader2, PlayCircle } from "lucide-react";

export default function Progress() {
  const { job } = useAppStore();

  if (!job || job.status === "idle") return null;

  // Determine steps timeline based on selected quality
  const getSteps = () => {
    const quality = job.quality?.toLowerCase() || "max";
    
    const baseSteps = [
      { id: "prep", label: "Preparing audio", match: ["preparing"] },
    ];

    if (quality === "fast") {
      baseSteps.push(
        { id: "mdx", label: "Running MDX-Net", match: ["separating vocals (mdx-net)...", "mdx-net"] },
      );
    } else if (quality === "high") {
      baseSteps.push(
        { id: "roformer", label: "Running BS-RoFormer", match: ["model 1/2: bs-roformer", "roformer"] },
        { id: "mdx", label: "Running MDX-Net", match: ["model 2/2: mdx-net", "mdx-net"] },
        { id: "ensemble", label: "Spectrogram Fusion", match: ["merging stems", "ensemble"] }
      );
    } else { // max
      baseSteps.push(
        { id: "roformer", label: "Running BS-RoFormer", match: ["model 1/3: bs-roformer", "roformer"] },
        { id: "mdx", label: "Running MDX-Net", match: ["model 2/3: mdx-net", "mdx-net"] },
        { id: "demucs", label: "Running HT-Demucs v4", match: ["model 3/3: ht-demucs", "demucs"] },
        { id: "ensemble", label: "Spectrogram Fusion", match: ["merging stems", "ensemble"] }
      );
    }

    baseSteps.push(
      { id: "export", label: "Exporting tracks", match: ["exporting"] },
      { id: "complete", label: "Complete", match: ["complete", "completed"] }
    );

    return baseSteps;
  };

  const steps = getSteps();
  const currentStepLower = job.step?.toLowerCase() || "";
  const currentStatus = job.status?.toLowerCase() || "";

  // Helper to find step status
  const getStepStatus = (stepIdx: number, stepMatch: string[]) => {
    if (currentStatus === "failed") return "failed";
    if (currentStatus === "cancelled") return "cancelled";
    if (currentStatus === "completed") return "completed";
    
    // Find active step index
    let activeIdx = 0;
    for (let i = 0; i < steps.length; i++) {
      const isMatch = steps[i].match.some(m => 
        currentStepLower.includes(m) || currentStatus.includes(m)
      );
      if (isMatch) {
        activeIdx = i;
        break;
      }
    }

    if (stepIdx < activeIdx) return "completed";
    if (stepIdx === activeIdx) return "active";
    return "pending";
  };

  return (
    <div className="w-full rounded-xl border border-zinc-800 bg-surface/30 p-5 glass-panel flex flex-col gap-6">
      
      {/* Header Info */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 border-b border-zinc-800/50 pb-4">
        <div>
          <span className="text-[10px] uppercase text-zinc-500 tracking-wider">Active Task</span>
          <h3 className="font-semibold text-zinc-200 mt-0.5 truncate max-w-md">{job.file_name}</h3>
        </div>
        <div className="flex items-center gap-4 text-right">
          {job.eta && (
            <div className="flex flex-col">
              <span className="text-[10px] uppercase text-zinc-500 tracking-wider">Remaining Time</span>
              <span className="text-sm font-semibold text-zinc-300 mt-0.5">{job.eta}</span>
            </div>
          )}
          <div className="flex flex-col">
            <span className="text-[10px] uppercase text-zinc-500 tracking-wider">Pipeline Progress</span>
            <span className="text-sm font-bold text-brand mt-0.5">{job.progress}%</span>
          </div>
        </div>
      </div>

      {/* Dynamic Progress Bar */}
      <div className="w-full bg-background/50 h-3 rounded-full overflow-hidden border border-zinc-800">
        <div 
          className={`h-full rounded-full transition-all duration-500 bg-gradient-to-r ${
            job.status === "failed" 
              ? "from-red-500 to-red-600" 
              : job.status === "cancelled" 
                ? "from-zinc-500 to-zinc-600" 
                : "from-brand to-indigo-500"
          }`}
          style={{ width: `${job.progress}%` }}
        />
      </div>

      {/* Horizontal Steps Timeline */}
      <div className="w-full grid grid-cols-2 md:grid-cols-4 lg:grid-flow-col auto-cols-max gap-4 justify-between pt-2">
        {steps.map((st, idx) => {
          const status = getStepStatus(idx, st.match);
          
          return (
            <div key={st.id} className="flex items-center gap-3">
              {/* Step indicator dot */}
              <div className="relative flex items-center justify-center shrink-0">
                {status === "completed" ? (
                  <div className="w-6 h-6 rounded-full bg-emerald-500/20 border border-emerald-500 flex items-center justify-center text-emerald-400">
                    <Check className="w-3.5 h-3.5 stroke-[3]" />
                  </div>
                ) : status === "active" ? (
                  <div className="w-6 h-6 rounded-full bg-brand/20 border border-brand flex items-center justify-center text-brand pulse-step">
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  </div>
                ) : (
                  <div className="w-6 h-6 rounded-full bg-zinc-900 border border-zinc-800 flex items-center justify-center text-zinc-600 text-xs font-semibold">
                    {idx + 1}
                  </div>
                )}
              </div>
              
              {/* Step label text */}
              <div className="flex flex-col">
                <span className={`text-xs font-medium transition-all ${
                  status === "completed" 
                    ? "text-emerald-400" 
                    : status === "active" 
                      ? "text-brand font-semibold" 
                      : "text-zinc-500"
                }`}>
                  {st.label}
                </span>
              </div>
            </div>
          );
        })}
      </div>

      {/* Error Output Card */}
      {job.status === "failed" && (
        <div className="mt-2 p-4 rounded-lg bg-red-950/20 border border-red-900/40 text-red-400 text-sm">
          <p className="font-bold flex items-center gap-2">
            <span className="inline-block w-2 h-2 rounded-full bg-red-500" />
            Separation Error:
          </p>
          <p className="mt-1 text-xs opacity-90 font-mono whitespace-pre-wrap">{job.error}</p>
        </div>
      )}
    </div>
  );
}
