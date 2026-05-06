"""Queue system using Redis/RQ."""

import json
import structlog
from typing import Any, Dict

from redis import Redis
from rq import Queue, Connection

from shared.config import Settings

logger = structlog.get_logger()
settings = Settings()

# Redis connection
redis_conn = Redis.from_url(settings.redis_url)

# Queues with priorities
high_queue = Queue("high", connection=redis_conn)
default_queue = Queue("default", connection=redis_conn)
low_queue = Queue("low", connection=redis_conn)


def enqueue_job(func, priority: str = "default", *args, **kwargs):
    """Enqueue a job with priority."""
    queues = {
        "high": high_queue,
        "default": default_queue,
        "low": low_queue,
    }
    queue = queues.get(priority, default_queue)
    job = queue.enqueue(func, *args, **kwargs)
    logger.info("job.enqueued", job_id=job.id, queue=priority)
    return job.id


async def enqueue_diagnostic(job_id: str, query: str, brand: str, models: list[str]):
    """Enqueue a diagnostic job."""
    from worker.tasks import process_diagnostic
    
    # Use high priority for small jobs, default for large
    priority = "high" if len(models) <= 2 else "default"
    
    job = enqueue_job(
        process_diagnostic,
        priority=priority,
        job_id=job_id,
        query=query,
        brand=brand,
        models=models,
    )
    return job
