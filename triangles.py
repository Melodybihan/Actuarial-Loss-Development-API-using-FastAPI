"""
API routes for actuarial loss development triangle endpoints.
"""

from fastapi import APIRouter, HTTPException
from ..models.schemas import (
    ChainLadderRequest,
    ChainLadderResult,
    BornhuetterFergusonRequest,
    BornhuetterFergusonResult,
)
from ..services.chain_ladder import run_chain_ladder
from ..services.bornhuetter_ferguson import run_bornhuetter_ferguson

router = APIRouter(prefix="/api/v1/triangles", tags=["Loss Development"])


@router.post(
    "/chain-ladder",
    response_model=ChainLadderResult,
    summary="Chain Ladder Projection",
    description="""
Project ultimate losses from a loss development triangle using the Chain Ladder method.

**How it works:**
- Calculates volume-weighted age-to-age development factors from observed triangle data
- Computes cumulative development factors (CDFs) from each development period to ultimate
- Applies CDFs to each accident year's latest observed loss to project ultimate
- IBNR = Ultimate - Latest Diagonal

**When to use:**
- Mature lines with stable development patterns
- When you have sufficient loss history to estimate reliable development factors
- Commercial auto, workers comp, general liability with long development tails
    """,
)
def chain_ladder(request: ChainLadderRequest) -> ChainLadderResult:
    triangle = request.triangle

    # Validate dimensions
    if len(triangle.accident_years) != len(triangle.values):
        raise HTTPException(
            status_code=422,
            detail=f"Mismatch: {len(triangle.accident_years)} accident years "
                   f"but {len(triangle.values)} rows in triangle values.",
        )

    if any(len(row) > len(triangle.development_periods) for row in triangle.values):
        raise HTTPException(
            status_code=422,
            detail="Some triangle rows have more columns than development periods defined.",
        )

    return run_chain_ladder(triangle, request.tail_factor)


@router.post(
    "/bornhuetter-ferguson",
    response_model=BornhuetterFergusonResult,
    summary="Bornhuetter-Ferguson Projection",
    description="""
Project ultimate losses using the Bornhuetter-Ferguson (BF) credibility method.

**How it works:**
- Calculates Chain Ladder CDFs to determine % of losses already developed
- BF IBNR = (1 - % developed) × Expected Ultimate
- BF Ultimate = Latest Diagonal + BF IBNR
- Blends observed experience with a priori expected losses

**When to use:**
- Immature accident years with limited development history
- New lines of business or rapidly changing books (e.g. cyber insurance)
- When chain ladder would be distorted by sparse or volatile early development
- Provides a stabilizing anchor when credibility is low
    """,
)
def bornhuetter_ferguson(request: BornhuetterFergusonRequest) -> BornhuetterFergusonResult:
    triangle = request.triangle
    n_years = len(triangle.accident_years)

    # Validate dimensions
    if len(triangle.values) != n_years:
        raise HTTPException(
            status_code=422,
            detail=f"Mismatch: {n_years} accident years but {len(triangle.values)} rows.",
        )
    if len(request.expected_loss_ratios) != n_years:
        raise HTTPException(
            status_code=422,
            detail=f"expected_loss_ratios must have one value per accident year ({n_years} required).",
        )
    if len(request.premiums) != n_years:
        raise HTTPException(
            status_code=422,
            detail=f"premiums must have one value per accident year ({n_years} required).",
        )
    if any(elr <= 0 or elr > 5 for elr in request.expected_loss_ratios):
        raise HTTPException(
            status_code=422,
            detail="Expected loss ratios should be between 0 and 5 (e.g. 0.65 = 65%).",
        )

    return run_bornhuetter_ferguson(request)


@router.get(
    "/methods",
    summary="Compare Methods",
    description="Returns a summary of available projection methods and guidance on when to use each.",
)
def get_methods():
    return {
        "methods": [
            {
                "name": "Chain Ladder",
                "endpoint": "/api/v1/triangles/chain-ladder",
                "best_for": "Mature lines with stable development patterns",
                "limitations": "Unstable with sparse or immature data",
                "typical_lines": ["Commercial Auto", "Workers Comp", "General Liability"],
            },
            {
                "name": "Bornhuetter-Ferguson",
                "endpoint": "/api/v1/triangles/bornhuetter-ferguson",
                "best_for": "Immature accident years, new or rapidly changing books",
                "limitations": "Relies on quality of a priori expected loss ratio",
                "typical_lines": ["Cyber", "New Programs", "Emerging Lines"],
            },
        ]
    }
