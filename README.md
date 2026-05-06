# AEO Platform

Production-ready AEO (Answer Engine Optimization) diagnostic and measurement platform.

## Architecture

```
┌─────────────────────────────────────────────────┐
│                     API Gateway (FastAPI)                │
│  - Auth (JWT), Rate limiting, Request validation        │
└──────────────────────┬──────────────────────────────┘
                            │
┌──────────────────────▼──────────────────────────────┐
│                   Job Queue (Redis + RQ)                     │
│  - Priority queues (high/medium/low)                        │
│  - Dead letter queue for failures                           │
└──────────────────────┬──────────────────────────────┘
                       │
        ┌──────────────┼──────────────┐
        ▼              ▼              ▼
┌─────────────┐ ┌─────────────┐ ┌─────────────┐
│ Worker Pool │ │ Worker Pool │ │ Worker Pool │
│ (LLM calls) │ │ (Processing) │ │ (Analysis)  │
└──────┬──────┘ └──────┬──────┘ └──────┬──────┘
       │               │               │
       └───────────────┼───────────────┘
                       ▼
┌─────────────────────────────────────────────────┐
│                   Data Layer                                 │
│  - PostgreSQL (transactions, jobs)                     │
│  - Redis (cache, queue)                               │
└─────────────────────────────────────────────────┘
```

## Quick Start

### Prerequisites
- Docker & Docker Compose
- Python 3.12+ (for local development)
- Terraform (for AWS deployment)

### Local Development

1. Copy environment file:
   ```bash
   cp .env.example .env
   # Edit .env and add your API keys
   ```

2. Start all services:
   ```bash
   docker-compose up -d
   ```

3. Check services are healthy:
   ```bash
   curl http://localhost:8000/health
   curl http://localhost:8000/ready
   ```

4. View logs:
   ```bash
   docker-compose logs -f api
   docker-compose logs -f worker
   ```

### Run Migrations

The database tables are auto-created on first run via `init_db()`. For production, use Alembic migrations (coming soon).

### API Documentation

Once running, visit:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Key Endpoints

| Endpoint | Method | Description |
|-----------|--------|-------------|
| `/health` | GET | Health check |
| `/ready` | GET | Readiness check |
| `/live` | GET | Liveness check |
| `/v1/diagnostic` | POST | Submit diagnostic job |
| `/v1/diagnostic/{job_id}` | GET | Get job status/results |
| `/v1/jobs` | GET | List all jobs |
| `/metrics` | GET | Prometheus metrics |

## Deployment

### AWS (Terraform)

```bash
cd infra/
terraform init
terraform plan -var="db_password=your_secure_password"
terraform apply -var="db_password=your_secure_password"
```

Outputs:
- RDS endpoint
- Redis endpoint
- S3 logs bucket

### Docker (Production)

```bash
docker build -f services/api/Dockerfile -t aeo-api .
docker build -f services/worker/Dockerfile -t aeo-worker .
docker-compose -f docker-compose.prod.yml up -d
```

## Testing

```bash
# API tests
cd services/api && pytest tests/ -v

# Worker tests
cd services/worker && pytest tests/ -v
```

## Monitoring

- **Prometheus**: http://localhost:9090
- **Grafana**: http://localhost:3000 (admin/admin)

## Project Structure

```
aeo-platform/
├── infra/              # Terraform infrastructure
│   ├── main.tf
│   ├── variables.tf
│   └── outputs.tf
├── services/
│   ├── api/            # FastAPI application
│   │   ├── main.py
│   │   ├── routes/
│   │   └── requirements.txt
│   └── worker/         # Celery worker
│       ├── tasks.py
│       └── requirements.txt
├── shared/            # Shared modules
│   ├── config.py
│   ├── database.py
│   ├── models.py
│   └── queue.py
├── .github/workflows/  # CI/CD
└── docker-compose.yml
```

## Configuration

All settings in `shared/config.py` (Pydantic Settings):
- Reads from `.env` file
- Environment variables override
- Typed and validated

Key settings:
- `database_url` - PostgreSQL connection
- `redis_url` - Redis connection
- `openai_api_key` / `anthropic_api_key` - LLM providers
- `rate_limit_per_minute` - API rate limiting
- `default_monthly_budget_cents` - Cost control

## Known Issues & Fixes Applied

✅ **Fixed**: Worker DatabaseTask session race condition (tasks.py)
✅ **Fixed**: Database pool settings parameterized (config.py)
✅ **Fixed**: sys.path fragility improved (main.py)
⚠️ **Pending**: Alembic migrations (currently uses `create_all`)

## License

Proprietary - All rights reserved
