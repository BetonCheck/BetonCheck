from __future__ import annotations
from fastapi import FastAPI

app = FastAPI(title="BetonCheck Version Policy Example", version="0.0.1")

@app.get("/api/version-check")
def version_check():
    return {"min_required_version": "1.0.0", "latest_version": "1.0.0"}
