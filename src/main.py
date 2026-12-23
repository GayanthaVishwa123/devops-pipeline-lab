import os

from fastapi import FastAPI

app = FastAPI(title="devops-pipeline-lab")


@app.get("/")
def read_root() -> dict[str, str]:
    return {
        "app": "devops-pipeline-lab",
        "status": "running",
        "version": os.getenv("APP_VERSION", "dev"),
        "environment": os.getenv("ENVIRONMENT", "local"),
    }


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


# how
# new
