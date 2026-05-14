"""
Unit tests for actuarial loss development API.

Tests cover:
- Chain Ladder method accuracy
- Bornhuetter-Ferguson method accuracy
- API endpoint validation
- Edge cases (fully developed triangles, single year)
"""

import pytest
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


# ─────────────────────────────────────────────
# Sample data
# ─────────────────────────────────────────────

SAMPLE_TRIANGLE = {
    "accident_years": [2020, 2021, 2022, 2023],
    "development_periods": [12, 24, 36, 48],
    "values": [
        [1000, 1500, 1750, 1850],
        [1100, 1650, 1900, None],
        [1200, 1750, None, None],
        [1300, None, None, None],
    ],
}

SAMPLE_CHAIN_LADDER_REQUEST = {
    "triangle": SAMPLE_TRIANGLE,
    "tail_factor": 1.0,
}

SAMPLE_BF_REQUEST = {
    "triangle": SAMPLE_TRIANGLE,
    "expected_loss_ratios": [0.65, 0.65, 0.67, 0.68],
    "premiums": [2800, 3000, 3200, 3400],
    "tail_factor": 1.0,
}


# ─────────────────────────────────────────────
# Health check
# ─────────────────────────────────────────────

def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_root():
    response = client.get("/")
    assert response.status_code == 200
    assert "chain_ladder" in response.json()["endpoints"]


# ─────────────────────────────────────────────
# Chain Ladder tests
# ─────────────────────────────────────────────

def test_chain_ladder_returns_200():
    response = client.post("/api/v1/triangles/chain-ladder", json=SAMPLE_CHAIN_LADDER_REQUEST)
    assert response.status_code == 200


def test_chain_ladder_result_structure():
    response = client.post("/api/v1/triangles/chain-ladder", json=SAMPLE_CHAIN_LADDER_REQUEST)
    result = response.json()
    assert "accident_years" in result
    assert "ultimate_losses" in result
    assert "ibnr" in result
    assert "total_ibnr" in result
    assert "development_factors" in result
    assert "cumulative_development_factors" in result


def test_chain_ladder_fully_developed_year():
    """Most mature accident year (2020) should have minimal IBNR with tail=1.0."""
    response = client.post("/api/v1/triangles/chain-ladder", json=SAMPLE_CHAIN_LADDER_REQUEST)
    result = response.json()
    # AY 2020 is fully developed — IBNR should be 0
    assert result["ibnr"][0] == 0.0


def test_chain_ladder_ibnr_positive():
    """All IBNR values should be non-negative."""
    response = client.post("/api/v1/triangles/chain-ladder", json=SAMPLE_CHAIN_LADDER_REQUEST)
    result = response.json()
    assert all(v >= 0 for v in result["ibnr"])


def test_chain_ladder_total_ibnr_equals_sum():
    """Total IBNR should equal sum of individual accident year IBNRs."""
    response = client.post("/api/v1/triangles/chain-ladder", json=SAMPLE_CHAIN_LADDER_REQUEST)
    result = response.json()
    assert abs(result["total_ibnr"] - sum(result["ibnr"])) < 0.01


def test_chain_ladder_ultimate_geq_latest():
    """Ultimate losses should always be >= latest diagonal."""
    response = client.post("/api/v1/triangles/chain-ladder", json=SAMPLE_CHAIN_LADDER_REQUEST)
    result = response.json()
    for ult, lat in zip(result["ultimate_losses"], result["latest_diagonal"]):
        assert ult >= lat


def test_chain_ladder_with_tail_factor():
    """With tail factor > 1.0, total IBNR should increase."""
    request_no_tail = {**SAMPLE_CHAIN_LADDER_REQUEST, "tail_factor": 1.0}
    request_with_tail = {**SAMPLE_CHAIN_LADDER_REQUEST, "tail_factor": 1.05}

    r1 = client.post("/api/v1/triangles/chain-ladder", json=request_no_tail).json()
    r2 = client.post("/api/v1/triangles/chain-ladder", json=request_with_tail).json()

    assert r2["total_ibnr"] > r1["total_ibnr"]


def test_chain_ladder_dev_factor_count():
    """Number of development factors should equal number of transitions."""
    response = client.post("/api/v1/triangles/chain-ladder", json=SAMPLE_CHAIN_LADDER_REQUEST)
    result = response.json()
    n_periods = len(SAMPLE_TRIANGLE["development_periods"])
    # n-1 transitions for n periods
    assert len(result["development_factors"]) == n_periods - 1


def test_chain_ladder_validation_accident_year_mismatch():
    """API should return 422 if accident years don't match triangle rows."""
    bad_request = {
        "triangle": {
            **SAMPLE_TRIANGLE,
            "accident_years": [2020, 2021],  # only 2 but 4 rows
        },
        "tail_factor": 1.0,
    }
    response = client.post("/api/v1/triangles/chain-ladder", json=bad_request)
    assert response.status_code == 422


# ─────────────────────────────────────────────
# Bornhuetter-Ferguson tests
# ─────────────────────────────────────────────

def test_bf_returns_200():
    response = client.post("/api/v1/triangles/bornhuetter-ferguson", json=SAMPLE_BF_REQUEST)
    assert response.status_code == 200


def test_bf_result_structure():
    response = client.post("/api/v1/triangles/bornhuetter-ferguson", json=SAMPLE_BF_REQUEST)
    result = response.json()
    assert "bf_ultimate" in result
    assert "bf_ibnr" in result
    assert "percent_developed" in result
    assert "expected_ultimate" in result
    assert "chain_ladder_ibnr" in result


def test_bf_percent_developed_between_0_and_1():
    """Percent developed should be between 0 and 1."""
    response = client.post("/api/v1/triangles/bornhuetter-ferguson", json=SAMPLE_BF_REQUEST)
    result = response.json()
    assert all(0 <= p <= 1 for p in result["percent_developed"])


def test_bf_most_mature_year_fully_developed():
    """Most mature accident year should be ~100% developed with tail=1.0."""
    response = client.post("/api/v1/triangles/bornhuetter-ferguson", json=SAMPLE_BF_REQUEST)
    result = response.json()
    # AY 2020 is fully developed — % developed should be 1.0
    assert result["percent_developed"][0] == 1.0


def test_bf_ibnr_decreases_with_maturity():
    """More mature accident years should have lower BF IBNR."""
    response = client.post("/api/v1/triangles/bornhuetter-ferguson", json=SAMPLE_BF_REQUEST)
    result = response.json()
    ibnr = result["bf_ibnr"]
    # Each successive year should have >= IBNR than prior (less developed)
    assert ibnr[0] <= ibnr[1] <= ibnr[2] <= ibnr[3]


def test_bf_validation_missing_elr():
    """API should return 422 if ELR count doesn't match accident years."""
    bad_request = {**SAMPLE_BF_REQUEST, "expected_loss_ratios": [0.65]}
    response = client.post("/api/v1/triangles/bornhuetter-ferguson", json=bad_request)
    assert response.status_code == 422


def test_bf_validation_invalid_elr():
    """API should return 422 for unreasonable ELR values."""
    bad_request = {**SAMPLE_BF_REQUEST, "expected_loss_ratios": [-0.1, 0.65, 0.67, 0.68]}
    response = client.post("/api/v1/triangles/bornhuetter-ferguson", json=bad_request)
    assert response.status_code == 422


# ─────────────────────────────────────────────
# Methods endpoint
# ─────────────────────────────────────────────

def test_methods_endpoint():
    response = client.get("/api/v1/triangles/methods")
    assert response.status_code == 200
    result = response.json()
    assert len(result["methods"]) == 2
    method_names = [m["name"] for m in result["methods"]]
    assert "Chain Ladder" in method_names
    assert "Bornhuetter-Ferguson" in method_names
