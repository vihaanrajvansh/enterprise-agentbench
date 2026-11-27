# Enterprise AgentBench

Enterprise AgentBench is a Python benchmark for evaluating AI agents on controlled business workflows, including customers, inventory, orders, finance, deliveries, policies, tool use, and state changes.

## Features

- SQLAlchemy-backed simulated business environment
- Customer, inventory, order, finance, and delivery services
- Policy and state evaluation utilities
- OpenAI-compatible Qwen model adapter
- Agent loop with tool execution and iteration limits
- Benchmark runner and JSON/text reporting
- FastAPI health and benchmark endpoints

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Set the Qwen API configuration only when running model-backed benchmarks:

```powershell
$env:QWEN_API_KEY="your-api-key"
$env:QWEN_BASE_URL="https://your-provider.example/v1"
```

## Run tests

```powershell
pytest -q
ruff check src tests
```

## Start the API

```powershell
uvicorn src.api.main:app --host 127.0.0.1 --port 8000
```

Available endpoints:

- `GET /health`
- `GET /benchmark/info`
- `POST /benchmark/run`

Example benchmark request:

```json
{
  "experiment_id": "customer-support-v1",
  "tasks": [
    {
      "task_id": "task-001",
      "instruction": "Look up customer CUST-001 and summarize their active status.",
      "category": "customer-service",
      "difficulty": "easy"
    }
  ]
}
```

## Training helpers

The `src/training` package provides dataset serialization and QLoRA configuration helpers for building supervised fine-tuning workflows. Connect these helpers to your preferred model runtime and training pipeline when you are ready to train.
