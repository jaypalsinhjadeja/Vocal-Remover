import logging
import queue
import sys
from typing import List

# Thread-safe queue to hold logs
LOG_QUEUE = queue.Queue(maxsize=1000)
SUBSCRIBERS: List[queue.Queue] = []

class QueueLogHandler(logging.Handler):
    """Custom logging handler that pushes log records into queues."""
    def emit(self, record):
        try:
            msg = self.format(record)
            # Push to global log history queue
            if LOG_QUEUE.full():
                try:
                    LOG_QUEUE.get_nowait()
                except queue.Empty:
                    pass
            LOG_QUEUE.put_nowait(msg)
            
            # Broadcast to all active websockets subscriptions
            for sub in SUBSCRIBERS:
                try:
                    sub.put_nowait(msg)
                except queue.Full:
                    pass
        except Exception:
            self.handleError(record)

def setup_app_logging():
    """Configure system logging to route through our QueueLogHandler."""
    logger = logging.getLogger("vocal_remover")
    logger.setLevel(logging.INFO)
    
    # Format log output
    formatter = logging.Formatter("[%(asctime)s] [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # WebSocket queue handler
    queue_handler = QueueLogHandler()
    queue_handler.setFormatter(formatter)
    logger.addHandler(queue_handler)
    
    return logger

# Initialize logger
app_logger = setup_app_logging()

def log_info(msg: str):
    app_logger.info(msg)

def log_error(msg: str):
    app_logger.error(msg)

def log_warning(msg: str):
    app_logger.warning(msg)

def register_log_subscriber() -> queue.Queue:
    """Create a queue for a new WebSocket logger subscription."""
    sub_queue = queue.Queue(maxsize=100)
    # Prefill with historical logs
    history = list(LOG_QUEUE.queue)
    for msg in history:
        sub_queue.put_nowait(msg)
    SUBSCRIBERS.append(sub_queue)
    return sub_queue

def unregister_log_subscriber(sub_queue: queue.Queue):
    """Clean up a subscription when the WebSocket disconnects."""
    if sub_queue in SUBSCRIBERS:
        SUBSCRIBERS.remove(sub_queue)
