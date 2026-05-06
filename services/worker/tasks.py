"""Celery worker tasks for AEO Platform."""

import asyncio
import time
import structlog
from typing import List, Dict, Any
from datetime import datetime
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from celery import Celery, Task
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy import select, update

from shared.config import Settings
from shared.models import DiagnosticJob, LLMResponse, JobStatus
from shared.database import Base

logger = structlog.get_logger()

settings = Settings()

# Celery app
app = Celery(
    "aeo_worker",
    broker=settings.redis_url,
    backend=settings.redis_url,
)

app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    task_track_started=True,
    task_time_limit=300,  # 5 minutes
    task_soft_time_limit=240,
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
)


# Database engine for worker
engine = create_async_engine(settings.database_url.replace("postgresql://", "postgresql+asyncpg://"))
AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class DatabaseTask(Task):
    """Task with database session management."""
    _db_session = None
    
    @property
    def db_session(self):
        if self._db_session is None:
            self._db_session = AsyncSessionLocal()
        return self._db_session
    
    def after_return(self, *args, **kwargs):
        if self._db_session is not None:
            asyncio.run(self._db_session.close())
            self._db_session = None


def get_llm_client(model: str):
    """Get LLM client based on model name."""
    if "gpt" in model.lower() or "o1" in model.lower():
        from openai import AsyncOpenAI
        return AsyncOpenAI(api_key=settings.openai_api_key)
    elif "claude" in model.lower():
        from anthropic import AsyncAnthropic
        return AsyncAnthropic(api_key=settings.anthropic_api_key)
    else:
        raise ValueError(f"Unknown model: {model}")


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=4, max=60),
    retry=retry_if_exception_type((Exception,)),
)
async def call_llm_with_retry(client, model: str, prompt: str, max_tokens: int = 1000):
    """Call LLM with retry logic."""
    start_time = time.time()
    
    try:
        if isinstance(client, type(get_llm_client("gpt")):
            response = await client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=max_tokens,
            )
            result = {
                "content": response.choices[0].message.content,
                "tokens_used": response.usage.total_tokens,
                "cost_cents": _calculate_openai_cost(model, response.usage.total_tokens),
            }
        elif isinstance(client, type(get_llm_client("claude"))):
            response = await client.messages.create(
                model=model,
                max_tokens=max_tokens,
                messages=[{"role": "user", "content": prompt}],
            )
            result = {
                "content": response.content[0].text,
                "tokens_used": response.usage.input_tokens + response.usage.output_tokens,
                "cost_cents": _calculate_anthropic_cost(model, response.usage),
            }
        else:
            raise ValueError(f"Unsupported client type")
        
        latency_ms = (time.time() - start_time) * 1000
        result["latency_ms"] = latency_ms
        return result
        
    except Exception as e:
        logger.error("llm.call_failed", model=model, error=str(e), exc_info=True)
        raise


def _calculate_openai_cost(model: str, tokens: int) -> int:
    """Calculate cost in cents for OpenAI models."""
    rates = {
        "gpt-4": 3.0,  # $0.03 per 1K tokens
        "gpt-4-turbo": 1.0,
        "gpt-3.5-turbo": 0.1,
    }
    rate = rates.get(model, 1.0)
    return int((tokens / 1000) * rate * 100)


def _calculate_anthropic_cost(model: str, usage) -> int:
    """Calculate cost in cents for Anthropic models."""
    rates = {
        "claude-3-opus": 1.50,
        "claude-3-sonnet": 0.30,
        "claude-3-haiku": 0.05,
    }
    rate = rates.get(model, 0.30)
    total_tokens = usage.input_tokens + usage.output_tokens
    return int((total_tokens / 1000) * rate * 100)


@app.task(bind=True, base=DatabaseTask)
def process_diagnostic(self, job_id: str, query: str, brand: str, models: List[str]):
    """Process a diagnostic job across multiple LLM models."""
    logger.info("job.started", job_id=job_id, query=query[:50], models=models)
    
    # Update job status to processing
    asyncio.run(_update_job_status(job_id, JobStatus.PROCESSING))
    
    results = []
    responses = []
    
    try:
        for model in models:
            try:
                client = get_llm_client(model)
                prompt = _build_diagnostic_prompt(query, brand)
                
                # Call LLM with retry
                llm_result = asyncio.run(
                    call_llm_with_retry(client, model, prompt)
                )
                
                # Store response
                response = LLMResponse(
                    id=str(__import__('uuid').uuid4()),
                    job_id=job_id,
                    model=model,
                    prompt=prompt,
                    response=llm_result["content"],
                    tokens_used=llm_result["tokens_used"],
                    cost_cents=llm_result["cost_cents"],
                    latency_ms=llm_result["latency_ms"],
                )
                responses.append(response)
                
                results.append({
                    "model": model,
                    "response": llm_result["content"],
                    "tokens_used": llm_result["tokens_used"],
                    "cost_cents": llm_result["cost_cents"],
                })
                
                logger.info(
                    "llm.call_success",
                    job_id=job_id,
                    model=model,
                    tokens=llm_result["tokens_used"],
                    cost_cents=llm_result["cost_cents"],
                )
                
            except Exception as e:
                logger.error("llm.call_failed", job_id=job_id, model=model, error=str(e))
                # Continue with other models
                continue
        
        # Calculate aggregate results
        aggregate = _calculate_aggregate_results(results, query, brand)
        
        # Update job with results
        asyncio.run(_complete_job(job_id, aggregate, responses))
        
        logger.info("job.completed", job_id=job_id, num_results=len(results))
        return {"job_id": job_id, "status": "completed", "results": results}
        
    except Exception as e:
        logger.error("job.failed", job_id=job_id, error=str(e), exc_info=True)
        asyncio.run(_fail_job(job_id, str(e)))
        raise


def _build_diagnostic_prompt(query: str, brand: str) -> str:
    """Build diagnostic prompt."""
    return f"""Analyze the search landscape for this query: "{query}"
Brand: {brand}

Provide:
1. Top 10 search results analysis
2. Competitor mentions
3. Sentiment analysis
4. Key themes
5. Recommendations for improvement

Be specific and actionable."""


def _calculate_aggregate_results(results: list, query: str, brand: str) -> dict:
    """Calculate aggregate results from multiple LLM responses."""
    if not results:
        return {"error": "No successful LLM calls"}
    
    total_cost = sum(r.get("cost_cents", 0) for r in results)
    total_tokens = sum(r.get("tokens_used", 0) for r in results)
    
    return {
        "query": query,
        "brand": brand,
        "num_models": len(results),
        "total_cost_cents": total_cost,
        "total_tokens": total_tokens,
        "average_latency_ms": sum(r.get("latency_ms", 0) for r in results) / len(results),
        "models_used": [r["model"] for r in results],
        "summary": f"Analyzed {len(results)} model responses for '{query}'",
    }


async def _update_job_status(job_id: str, status: str):
    """Update job status in database."""
    async with AsyncSessionLocal() as session:
        await session.execute(
            update(DiagnosticJob)
            .where(DiagnosticJob.id == job_id)
            .values(status=status, updated_at=datetime.utcnow())
        )
        await session.commit()


async def _complete_job(job_id: str, result: dict, responses: list):
    """Complete job with results."""
    async with AsyncSessionLocal() as session:
        # Add responses
        for resp in responses:
            session.add(resp)
        
        # Update job
        await session.execute(
            update(DiagnosticJob)
            .where(DiagnosticJob.id == job_id)
            .values(
                status=JobStatus.COMPLETED,
                result=result,
                completed_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            )
        )
        await session.commit()


async def _fail_job(job_id: str, error: str):
    """Mark job as failed."""
    async with AsyncSessionLocal() as session:
        await session.execute(
            update(DiagnosticJob)
            .where(DiagnosticJob.id == job_id)
            .values(
                status=JobStatus.FAILED,
                error=error,
                updated_at=datetime.utcnow(),
            )
        )
        await session.commit()
