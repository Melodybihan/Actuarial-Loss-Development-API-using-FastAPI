"""
Chain Ladder loss development method.

The Chain Ladder method is the most widely used technique in actuarial science
for projecting ultimate losses from an incomplete development triangle.

Algorithm:
1. Calculate age-to-age development factors from observed triangle data
2. Calculate cumulative development factors (CDFs) from each period to ultimate
3. Apply CDFs to each accident year's latest diagonal to project ultimate losses
4. IBNR = Ultimate - Latest Diagonal
"""

from typing import List, Optional, Tuple
from ..models.schemas import (
    LossTriangle,
    ChainLadderResult,
    DevelopmentFactor,
)


def _pad_triangle(values: List[List[Optional[float]]], n_cols: int) -> List[List[Optional[float]]]:
    """Pad all rows to the same length with None."""
    return [row + [None] * (n_cols - len(row)) for row in values]


def _extract_latest_diagonal(triangle: List[List[Optional[float]]]) -> List[float]:
    """
    Extract the latest observed value for each accident year.
    Returns the last non-None value in each row.
    """
    latest = []
    for row in triangle:
        observed = [v for v in row if v is not None]
        latest.append(observed[-1] if observed else 0.0)
    return latest


def _count_filled_periods(row: List[Optional[float]]) -> int:
    """Count how many development periods are observed in a row."""
    return sum(1 for v in row if v is not None)


def _calculate_age_to_age_factors(
    triangle: List[List[Optional[float]]]
) -> List[Tuple[float, float]]:
    """
    Calculate weighted average and simple average age-to-age factors for each
    development period transition.

    Weighted average = sum(next period values) / sum(current period values)
    Simple average = arithmetic mean of individual link ratios

    Returns:
        List of (weighted_avg, simple_avg) tuples, one per period transition.
    """
    n_cols = len(triangle[0]) if triangle else 0
    factors = []

    for col in range(n_cols - 1):
        numerators = []
        denominators = []
        ratios = []

        for row in triangle:
            current = row[col] if col < len(row) else None
            next_val = row[col + 1] if col + 1 < len(row) else None

            if current is not None and next_val is not None and current > 0:
                numerators.append(next_val)
                denominators.append(current)
                ratios.append(next_val / current)

        if denominators:
            weighted_avg = sum(numerators) / sum(denominators)
            simple_avg = sum(ratios) / len(ratios)
        else:
            # No data available for this transition — default to 1.0
            weighted_avg = 1.0
            simple_avg = 1.0

        factors.append((weighted_avg, simple_avg))

    return factors


def _calculate_cdfs(
    age_to_age_factors: List[float],
    tail_factor: float
) -> List[float]:
    """
    Calculate cumulative development factors (CDFs) from each period to ultimate.

    CDFs are computed right to left:
      CDF[last] = tail_factor
      CDF[i] = age_to_age[i] * CDF[i+1]

    Returns list of CDFs with length = number of development periods.
    The first CDF corresponds to the earliest development period.
    """
    cdfs = [tail_factor]
    for factor in reversed(age_to_age_factors):
        cdfs.insert(0, cdfs[0] * factor)
    return cdfs


def run_chain_ladder(
    triangle: LossTriangle,
    tail_factor: float = 1.0
) -> ChainLadderResult:
    """
    Project ultimate losses using the Chain Ladder method.

    Args:
        triangle:    LossTriangle object with accident years, dev periods, and values
        tail_factor: Development factor beyond the last observed period

    Returns:
        ChainLadderResult containing ultimate losses, IBNR, and diagnostic factors
    """
    n_cols = len(triangle.development_periods)
    padded = _pad_triangle(triangle.values, n_cols)

    # Step 1: Age-to-age factors
    ata_factors = _calculate_age_to_age_factors(padded)
    selected_factors = [f[0] for f in ata_factors]  # use weighted average

    # Step 2: Cumulative development factors
    cdfs = _calculate_cdfs(selected_factors, tail_factor)

    # Step 3: Latest diagonal
    latest_diagonal = _extract_latest_diagonal(padded)

    # Step 4: Project ultimate for each accident year
    ultimate_losses = []
    for i, row in enumerate(padded):
        filled = _count_filled_periods(row)
        # CDF index: filled periods means we are at development_periods[filled-1]
        # We need CDF from that period to ultimate, which is cdfs[filled-1]
        cdf = cdfs[filled - 1] if filled > 0 else tail_factor
        ultimate = latest_diagonal[i] * cdf
        ultimate_losses.append(round(ultimate, 2))

    # Step 5: IBNR
    ibnr = [round(ult - lat, 2) for ult, lat in zip(ultimate_losses, latest_diagonal)]
    total_ibnr = round(sum(ibnr), 2)

    # Format development factors for output
    dev_periods = triangle.development_periods
    dev_factors_out = []
    for i, (weighted, simple) in enumerate(ata_factors):
        if i + 1 < len(dev_periods):
            period_label = f"{dev_periods[i]}-{dev_periods[i + 1]}"
        else:
            period_label = f"{dev_periods[i]}-ult"
        dev_factors_out.append(
            DevelopmentFactor(
                period=period_label,
                weighted_average=round(weighted, 4),
                simple_average=round(simple, 4),
                selected=round(weighted, 4),
            )
        )

    return ChainLadderResult(
        accident_years=triangle.accident_years,
        latest_diagonal=[round(v, 2) for v in latest_diagonal],
        ultimate_losses=ultimate_losses,
        ibnr=ibnr,
        total_ibnr=total_ibnr,
        development_factors=dev_factors_out,
        cumulative_development_factors=[round(c, 4) for c in cdfs],
        tail_factor=tail_factor,
    )
