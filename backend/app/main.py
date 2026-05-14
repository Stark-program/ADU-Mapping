from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.api import scans, properties, renders

settings = get_settings()

app = FastAPI(
    title="ADU Marketing Tool",
    description="Automated ADU-eligible property discovery and lead generation for contractors",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(scans.router, prefix="/api/scans", tags=["scans"])
app.include_router(properties.router, prefix="/api/properties", tags=["properties"])
app.include_router(renders.router, prefix="/api/renders", tags=["renders"])


@app.get("/api/health")
async def health_check():
    return {"status": "ok", "version": "0.1.0"}
