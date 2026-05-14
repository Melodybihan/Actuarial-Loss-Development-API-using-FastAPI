"""
Bornhuetter-Ferguson (BF) loss development method.

The BF method is a credibility-weighted blend of the Chain Ladder method
and an a priori expected loss estimate. It is particularly valuable when:
  - The accident year is immature (little data observed)
  - The book is new or rapidly changing
  - Chain ladder would produce unreliable results due to sparse data

Algorithm:
  1. Calculate CDFs using Chain Ladder
  2. % developed = 1 / CDF  (proportion of ultimate already reported)
  3. Expected ultimate = Premium × Expected Loss Ratio
  4. BF IBNR = (1 - % developed) × Expected Ultimate
  5. BF Ultimate = Latest Diagonal + BF IBNR

Interpretation:
  - For mature years (high % developed), BF ≈ Chain Ladder
  - For immature years (low % developed), BF leans on a priori expected losses
  - This prevents volatile early development from distorting ultimate projections
"""

from typing import List
from ..models.schemas import (
    LossTriangle,
    BornhuetterFergusonRequest,
    BornhuetterFergusonResult,
)
from .chain_ladder import (
    _pad_triangle,
    _extract_latest_diagonal,
    _count_filled_periods,
    _calculate_age_to_age_factors,
    _calculate_cdfs,
    run_chain_ladder,
)


def run_bornhuetter_ferguson(
    request: BornhuetterFergusonRequest,
) -> BornhuetterFergusonResult:
    """
    Project ultimate losses using the Bornhuetter-Ferguson method.

    BF blends observed development (chain ladder) with a priori expected losses,
    weighting each by the maturity of the accident year.

    Args:
        request: BornhuetterFergusonRequest containing triangle, ELRs, premiums, tail

    Returns:
        BornhuetterFergusonResult with BF ultimates, IBNR, and Chain Ladder comparison
    """
    triangle = request.triangle
    elrs = request.expected_loss_ratios
    premiums = request.premiums
    tail_factor = request.tail_factor

    n_cols = len(triangle.development_periods)
    padded = _pad_triangle(triangle.values, n_cols)

    # ── Step 1: Get CDFs via Chain Ladder ──────────────────────────────────────
    ata_factors = _calculate_age_to_age_factors(padded)
    selected_factors = [f[0] for f in ata_factors]
    cdfs = _calculate_cdfs(selected_factors, tail_factor)

    # ── Step 2: Latest diagonal ────────────────────────────────────────────────
    latest_diagonal = _extract_latest_diagonal(padded)

    # ── Step 3: Percent developed and expected ultimate ────────────────────────
    percent_developed = []
    expected_ultimate = []

    for i, row in enumerate(padded):
        filled = _count_filled_periods(row)
        cdf = cdfs[filled - 1] if filled > 0 else tail_factor

        pct_dev = round(1.0 / cdf, 4) if cdf > 0 else 0.0
        percent_developed.append(pct_dev)

        exp_ult = round(premiums[i] * elrs[i], 2)
        expected_ultimate.append(exp_ult)

    # ── Step 4: BF IBNR and Ultimate ──────────────────────────────────────────
    # BF IBNR = (1 - % developed) × Expected Ultimate
    # BF Ultimate = Latest Diagonal + BF IBNR
    bf_ibnr = [
        round((1.0 - pct) * exp_ult, 2)
        for pct, exp_ult in zip(percent_developed, expected_ultimate)
    ]
    bf_ultimate = [
        round(latest + ibnr, 2)
        for latest, ibnr in zip(latest_diagonal, bf_ibnr)
    ]
    total_ibnr = round(sum(bf_ibnr), 2)

    # ── Step 5: Chain Ladder IBNR for comparison ──────────────────────────────
    cl_result = run_chain_ladder(triangle, tail_factor)
    chain_ladder_ibnr = cl_result.ibnr

    return BornhuetterFergusonResult(
        accident_years=triangle.accident_years,
        latest_diagonal=[round(v, 2) for v in latest_diagonal],
        expected_ultimate=expected_ultimate,
        percent_developed=percent_developed,
        bf_ibnr=bf_ibnr,
        bf_ultimate=bf_ultimate,
        total_ibnr=total_ibnr,
        chain_ladder_ibnr=chain_ladder_ibnr,
        tail_factor=tail_factor,
    )
