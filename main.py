"""
Actuarial Loss Development API

A production-ready REST API for projecting ultimate insurance losses
using standard actuarial methods: Chain Ladder and Bornhuetter-Ferguson.

Built with FastAPI. Interactive docs available at /docs.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import triangles
from app.models.schemas import HealthResponse

app = FastAPI(
    title="Actuarial Loss Development API",
    description="""
## Actuarial Loss Development API

A REST API for projecting ultimate insurance losses from development triangles.

### Available Methods

| Method | Best For |
|--------|----------|
| **Chain Ladder** | Mature lines with stable development patterns |
| **Bornhuetter-Ferguson** | Immature years, new or sparse books |

### Supported Lines of Business
- Commercial Auto
- Cyber Liability
- General Liability
- Workers Compensation
- Any line with a loss development triangle

### Quick Start
1. Submit a loss triangle to `/api/v1/triangles/chain-ladder`
2. Compare with BF at `/api/v1/triangles/bornhuetter-ferguson`
3. Use `/api/v1/triangles/methods` for guidance on which method to use
    """,
    version="1.0.0",
    contact={
        "name": "Bihan He",
        "url": "https://github.com/bihanhe",
    },
)

# CORS — allow all origins for demo purposes
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(triangles.router)


@app.get("/health", response_model=HealthResponse, tags=["Health"])
def health_check():
    return HealthResponse(
        status="ok",
        version="1.0.0",
        description="Actuarial Loss Development API is running",
    )


@app.get("/", tags=["Health"])
def root():
    return {
        "message": "Actuarial Loss Development API",
        "docs": "/docs",
        "health": "/health",
        "endpoints": {
            "chain_ladder": "/api/v1/triangles/chain-ladder",
            "bornhuetter_ferguson": "/api/v1/triangles/bornhuetter-ferguson",
            "methods": "/api/v1/triangles/methods",
        },
    }
