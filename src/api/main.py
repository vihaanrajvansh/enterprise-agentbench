from contextlib import asynccontextmanager

from fastapi import FastAPI

from src.api.routes import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.application_ready = True

    yield

    app.state.application_ready = False


app = FastAPI(
    title="Enterprise AgentBench",
    description=(
        "A benchmark for evaluating AI agents "
        "on simulated business workflows."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "src.api.main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
    )