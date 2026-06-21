"use client";

import React, { useEffect, useRef, useState } from "react";
import { useAppStore } from "@/store/useAppStore";
import { Terminal, Trash2, ArrowDownCircle } from "lucide-react";

export default function LogViewer() {
  const { logs, addLog, clearLogs, job } = useAppStore();
  const containerRef = useRef<HTMLDivElement>(null);
  const [autoScroll, setAutoScroll] = useState(true);

  // Connect to websocket logs
  useEffect(() => {
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const host = window.location.host;
    const socket = new WebSocket(`${protocol}//${host}/api/ws/logs`);

    socket.onmessage = (event) => {
      addLog(event.data);
    };

    socket.onerror = (err) => {
      console.error("Logs WebSocket error:", err);
    };

    return () => {
      socket.close();
    };
  }, [addLog]);

  // Scroll to bottom helper
  useEffect(() => {
    if (autoScroll && containerRef.current) {
      containerRef.current.scrollTop = containerRef.current.scrollHeight;
    }
  }, [logs, autoScroll]);

  const handleScroll = (e: React.UIEvent<HTMLDivElement>) => {
    const target = e.currentTarget;
    // If user scrolled up slightly, disable autoScroll. If they scrolled to the bottom, re-enable it.
    const isAtBottom = Math.abs(target.scrollHeight - target.clientHeight - target.scrollTop) < 10;
    setAutoScroll(isAtBottom);
  };

  const forceScrollToBottom = () => {
    if (containerRef.current) {
      containerRef.current.scrollTop = containerRef.current.scrollHeight;
      setAutoScroll(true);
    }
  };

  return (
    <div className="w-full rounded-xl border border-zinc-800 bg-black/60 p-5 glass-panel flex flex-col gap-3 font-mono">
      <div className="flex items-center justify-between border-b border-zinc-800/80 pb-3">
        <div className="flex items-center gap-2 text-zinc-400">
          <Terminal className="w-4 h-4" />
          <span className="text-xs font-semibold uppercase tracking-wider">Inference Output Logs</span>
        </div>
        <div className="flex items-center gap-2">
          {!autoScroll && logs.length > 0 && (
            <button
              onClick={forceScrollToBottom}
              className="flex items-center gap-1 text-[10px] bg-brand/10 hover:bg-brand/20 text-brand px-2 py-1 rounded transition-all"
            >
              <ArrowDownCircle className="w-3.5 h-3.5" />
              Scroll to bottom
            </button>
          )}
          <button
            onClick={clearLogs}
            disabled={logs.length === 0}
            className="text-zinc-500 hover:text-zinc-300 disabled:opacity-30 disabled:pointer-events-none transition-all p-1"
            title="Clear Terminal Logs"
          >
            <Trash2 className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Logs container box */}
      <div
        ref={containerRef}
        onScroll={handleScroll}
        className="w-full h-48 overflow-y-auto bg-black/30 rounded-lg p-3 border border-zinc-900 text-[11px] leading-relaxed text-zinc-400 flex flex-col gap-1 select-text scroll-smooth"
      >
        {logs.length === 0 ? (
          <div className="flex items-center justify-center h-full text-zinc-600 italic">
            Waiting for separation process to start... logs will output here.
          </div>
        ) : (
          logs.map((log, index) => {
            let colorClass = "text-zinc-400";
            if (log.includes("[ERROR]")) {
              colorClass = "text-red-400 font-semibold";
            } else if (log.includes("[WARNING]")) {
              colorClass = "text-amber-400";
            } else if (log.includes(">>>")) {
              colorClass = "text-brand-light font-medium";
            } else if (log.includes("completed successfully")) {
              colorClass = "text-emerald-400 font-semibold";
            }
            
            return (
              <div key={index} className={`${colorClass} whitespace-pre-wrap break-all`}>
                {log}
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
