import threading
import time
import queue
import asyncio
from typing import Dict, Any, List, Optional
from app.utils.logging import log_info, log_error, log_warning

class ActiveJob:
    def __init__(self, job_id: str, file_name: str, quality: str, output_format: str):
        self.job_id = job_id
        self.file_name = file_name
        self.quality = quality
        self.output_format = output_format
        self.status = "preparing"  # preparing, running, ensembling, exporting, completed, failed, cancelled
        self.progress = 0.0
        self.step = "Preparing audio"
        self.eta = ""
        self.error: Optional[str] = None
        self.vocals_path: Optional[str] = None
        self.instrumental_path: Optional[str] = None
        self.cancel_event = threading.Event()
        self.start_time = time.time()

class JobManager:
    def __init__(self):
        self.current_job: Optional[ActiveJob] = None
        self.subscribers: List[queue.Queue] = []
        self._lock = threading.Lock()

    def create_job(self, job_id: str, file_name: str, quality: str, output_format: str) -> ActiveJob:
        with self._lock:
            if self.current_job and self.current_job.status not in ["completed", "failed", "cancelled"]:
                raise ValueError("A separation job is already running.")
            
            self.current_job = ActiveJob(job_id, file_name, quality, output_format)
            self.broadcast_status()
            return self.current_job

    def get_job(self) -> Optional[ActiveJob]:
        with self._lock:
            return self.current_job

    def update_progress(self, progress: float, step: str, eta: str = ""):
        with self._lock:
            if not self.current_job:
                return
            self.current_job.status = "running"
            self.current_job.progress = round(progress, 1)
            self.current_job.step = step
            self.current_job.eta = eta
            self.broadcast_status()

    def complete_job(self, vocals_path: str, instrumental_path: str):
        with self._lock:
            if not self.current_job:
                return
            self.current_job.status = "completed"
            self.current_job.progress = 100.0
            self.current_job.step = "Complete"
            self.current_job.eta = ""
            self.current_job.vocals_path = vocals_path
            self.current_job.instrumental_path = instrumental_path
            log_info(f"Job {self.current_job.job_id} completed successfully.")
            self.broadcast_status()

    def fail_job(self, error_msg: str):
        with self._lock:
            if not self.current_job:
                return
            self.current_job.status = "failed"
            self.current_job.step = "Failed"
            self.current_job.error = error_msg
            log_error(f"Job {self.current_job.job_id} failed: {error_msg}")
            self.broadcast_status()

    def cancel_job(self) -> bool:
        with self._lock:
            if not self.current_job or self.current_job.status in ["completed", "failed", "cancelled"]:
                return False
            
            log_warning(f"Cancelling job {self.current_job.job_id}...")
            self.current_job.cancel_event.set()
            self.current_job.status = "cancelled"
            self.current_job.step = "Cancelled"
            self.current_job.progress = 0.0
            self.broadcast_status()
            return True

    def check_cancelled(self):
        """Helper for separation pipeline to query cancellation status and abort."""
        if self.current_job and self.current_job.cancel_event.is_set():
            raise InterruptedError("Separation task aborted by user.")

    def register_progress_subscriber(self) -> queue.Queue:
        q = queue.Queue(maxsize=10)
        # Seed with current state
        if self.current_job:
            q.put_nowait(self.serialize_job(self.current_job))
        self.subscribers.append(q)
        return q

    def unregister_progress_subscriber(self, q: queue.Queue):
        if q in self.subscribers:
            self.subscribers.remove(q)

    def broadcast_status(self):
        if not self.current_job:
            return
        data = self.serialize_job(self.current_job)
        for sub in self.subscribers:
            try:
                # Clear old message if full to prevent blocking
                if sub.full():
                    try:
                        sub.get_nowait()
                    except queue.Empty:
                        pass
                sub.put_nowait(data)
            except Exception:
                pass

    def serialize_job(self, job: ActiveJob) -> Dict[str, Any]:
        return {
            "job_id": job.job_id,
            "file_name": job.file_name,
            "quality": job.quality,
            "output_format": job.output_format,
            "status": job.status,
            "progress": job.progress,
            "step": job.step,
            "eta": job.eta,
            "error": job.error,
            "vocals_path": job.vocals_path,
            "instrumental_path": job.instrumental_path
        }

# Global instance
job_manager = JobManager()
