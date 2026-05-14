"""
Pydantic schemas for actuarial loss development API request and response models.
"""

from pydantic import BaseModel, Field
from typing import List, Optional


# ─────────────────────────────────────────────
# Shared input models
# ─────────────────────────────────────────────

class LossTriangle(BaseModel):
    """
    A loss development triangle.

    Rows represent accident years, columns represent development periods.
    Use None for cells not yet observed (upper-right portion of triangle).
    Values should be cumulative losses in dollars or thousands.
    """
    accident_years: List[int] = Field(
        ...,
        description="List of accident year labels e.g. [2020, 2021, 2022, 2023]"
    )
    development_periods: List[int] = Field(
        ...,
        description="Development period labels in months e.g. [12, 24, 36, 48]"
    )
    values: List[List[Optional[float]]] = Field(
        ...,
        description="Triangle values. Rows = accident years, cols = dev periods. Use null for unobserved cells."
    )

    class Config:
        json_schema_extra = {
            "example": {
                "accident_years": [2020, 2021, 2022, 2023],
                "development_periods": [12, 24, 36, 48],
                "values": [
                    [1000, 1500, 1750, 1850],
                    [1100, 1650, 1900, None],
                    [1200, 1750, None, None],
                    [1300, None, None, None]
                ]
            }
        }


# ─────────────────────────────────────────────
# Chain Ladder models
# ─────────────────────────────────────────────

class ChainLadderRequest(BaseModel):
    """Request body for Chain Ladder projection."""
    triangle: LossTriangle
    tail_factor: float = Field(
        default=1.0,
        ge=1.0,
        description="Tail development factor applied beyond the last observed period. Use 1.0 if fully developed."
    )


class DevelopmentFactor(BaseModel):
    """Age-to-age development factor for a single period transition."""
    period: str = Field(description="e.g. '12-24', '24-36'")
    weighted_average: float = Field(description="Volume-weighted average factor")
    simple_average: float = Field(description="Unweighted average factor")
    selected: float = Field(description="Selected factor used in projection (defaults to weighted average)")


class ChainLadderResult(BaseModel):
    """Chain Ladder projection results."""
    accident_years: List[int]
    latest_diagonal: List[float] = Field(description="Most recent observed loss for each accident year")
    ultimate_losses: List[float] = Field(description="Projected ultimate losses")
    ibnr: List[float] = Field(description="IBNR per accident year (Ultimate - Latest)")
    total_ibnr: float = Field(description="Total IBNR across all accident years")
    development_factors: List[DevelopmentFactor] = Field(description="Age-to-age factors used")
    cumulative_development_factors: List[float] = Field(description="CDFs from each period to ultimate")
    tail_factor: float


# ─────────────────────────────────────────────
# Bornhuetter-Ferguson models
# ─────────────────────────────────────────────

class BornhuetterFergusonRequest(BaseModel):
    """Request body for Bornhuetter-Ferguson projection."""
    triangle: LossTriangle
    expected_loss_ratios: List[float] = Field(
        ...,
        description="A priori expected loss ratio for each accident year (e.g. 0.65 = 65%)"
    )
    premiums: List[float] = Field(
        ...,
        description="Earned premium for each accident year"
    )
    tail_factor: float = Field(
        default=1.0,
        ge=1.0,
        description="Tail development factor"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "triangle": {
                    "accident_years": [2020, 2021, 2022, 2023],
                    "development_periods": [12, 24, 36, 48],
                    "values": [
                        [1000, 1500, 1750, 1850],
                        [1100, 1650, 1900, None],
                        [1200, 1750, None, None],
                        [1300, None, None, None]
                    ]
                },
                "expected_loss_ratios": [0.65, 0.65, 0.67, 0.68],
                "premiums": [2800, 3000, 3200, 3400],
                "tail_factor": 1.02
            }
        }


class BornhuetterFergusonResult(BaseModel):
    """Bornhuetter-Ferguson projection results."""
    accident_years: List[int]
    latest_diagonal: List[float] = Field(description="Most recent observed loss for each accident year")
    expected_ultimate: List[float] = Field(description="A priori expected ultimate loss (premium × ELR)")
    percent_developed: List[float] = Field(description="Proportion of losses expected to be reported (1 / CDF)")
    bf_ibnr: List[float] = Field(description="BF IBNR = (1 - % developed) × expected ultimate")
    bf_ultimate: List[float] = Field(description="BF Ultimate = latest diagonal + BF IBNR")
    total_ibnr: float = Field(description="Total BF IBNR across all accident years")
    chain_ladder_ibnr: List[float] = Field(description="Chain ladder IBNR for comparison")
    tail_factor: float


# ─────────────────────────────────────────────
# Health check
# ─────────────────────────────────────────────

class HealthResponse(BaseModel):
    status: str
    version: str
    description: str
