from fastapi import APIRouter, HTTPException

from src.api.schemas import (
    APIMessage,
    BenchmarkRunRequest,
    BenchmarkRunResponse,
    HealthResponse,
)
from src.benchmarking.benchmark_runner import (
    BenchmarkRunner,
    BenchmarkRunnerError,
)


router = APIRouter()


benchmark_runner: BenchmarkRunner | None = None


def configure_benchmark_runner(
    runner: BenchmarkRunner,
) -> None:
    global benchmark_runner
    benchmark_runner = runner


@router.get(
    "/health",
    response_model=HealthResponse,
)
def health_check() -> HealthResponse:
    return HealthResponse(
        status="healthy",
        application="Enterprise AgentBench",
        version="1.0.0",
    )


@router.get(
    "/benchmark/info",
)
def benchmark_info() -> dict[str, str]:
    return {
        "name": "Enterprise AgentBench",
        "description": (
            "A benchmark for evaluating AI agents "
            "on simulated business workflows."
        ),
        "version": "1.0.0",
    }


@router.post(
    "/benchmark/run",
    response_model=BenchmarkRunResponse,
)
def run_benchmark(
    request: BenchmarkRunRequest,
) -> BenchmarkRunResponse:
    if benchmark_runner is None:
        raise HTTPException(
            status_code=503,
            detail="Benchmark runner has not been configured.",
        )

    try:
        result = benchmark_runner.run(
            tasks=[
                task.model_dump()
                for task in request.tasks
            ]
        )

        return BenchmarkRunResponse(
            **BenchmarkRunner.serialize_result(result)
        )

    except BenchmarkRunnerError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="The benchmark could not be completed.",
        ) from exc


@router.get(
    "/",
    response_model=APIMessage,
)
def root() -> APIMessage:
    return APIMessage(
        message="Enterprise AgentBench API is running."
    )