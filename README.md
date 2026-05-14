# Actuarial Loss Development API

A production-ready REST API for projecting ultimate insurance losses from development triangles using standard actuarial methods.

Built with **FastAPI** · **Pydantic** · **Python 3.12**

---

## Overview

Loss development is a core actuarial problem: given incomplete triangle data (losses observed at various development stages), project what the **ultimate** losses will be once all claims are fully settled.

This API implements two industry-standard methods:

| Method | Best For |
|--------|----------|
| **Chain Ladder** | Mature lines with stable development patterns |
| **Bornhuetter-Ferguson** | Immature years, new or sparse books (e.g. cyber) |

---

## Background

### What is a Loss Development Triangle?

A loss development triangle organises cumulative losses by:
- **Rows** = Accident year (when the loss occurred)
- **Columns** = Development age in months (how long since the accident year)

```
AY \ Dev   12m      24m      36m      48m
2020     1,000    1,500    1,750    1,850   ← fully developed
2021     1,100    1,650    1,900     null   ← 3 periods observed
2022     1,200    1,750     null     null   ← 2 periods observed
2023     1,300     null     null     null   ← 1 period observed
```

Claims take time to settle, so earlier accident years have more development history. The goal is to project the `null` cells to estimate **IBNR** (Incurred But Not Reported reserves).

### Chain Ladder Method

1. Calculate **age-to-age development factors** from observed data
2. Multiply factors to get **cumulative development factors (CDFs)** to ultimate
3. Apply CDFs to each accident year's latest observed value
4. `IBNR = Ultimate − Latest Diagonal`

### Bornhuetter-Ferguson Method

A credibility blend of chain ladder and a priori expected losses:

```
Expected Ultimate  = Premium × Expected Loss Ratio
% Developed        = 1 / CDF
BF IBNR            = (1 − % Developed) × Expected Ultimate
BF Ultimate        = Latest Diagonal + BF IBNR
```

**Why BF over Chain Ladder for immature/sparse data:**  
For a new cyber book with only 1–2 years of data, chain ladder development factors are unreliable. BF anchors the projection to an actuarially justified expected loss ratio, preventing volatile early development from distorting the reserve estimate.

---

## Getting Started

### Prerequisites

- Python 3.10+
- pip

### Installation

```bash
git clone https://github.com/yourusername/actuarial-loss-api.git
cd actuarial-loss-api
pip install -r requirements.txt
```

### Run the API

```bash
uvicorn main:app --reload
```

API available at `http://localhost:8000`  
Interactive docs at `http://localhost:8000/docs`

---

## API Endpoints

### `POST /api/v1/triangles/chain-ladder`

Project ultimate losses using the Chain Ladder method.

**Request:**
```json
{
  "triangle": {
    "accident_years": [2020, 2021, 2022, 2023],
    "development_periods": [12, 24, 36, 48],
    "values": [
      [1000, 1500, 1750, 1850],
      [1100, 1650, 1900, null],
      [1200, 1750, null, null],
      [1300, null, null, null]
    ]
  },
  "tail_factor": 1.02
}
```

**Response:**
```json
{
  "accident_years": [2020, 2021, 2022, 2023],
  "latest_diagonal": [1850.0, 1900.0, 1750.0, 1300.0],
  "ultimate_losses": [1887.0, 1976.42, 1974.03, 1876.93],
  "ibnr": [37.0, 76.42, 224.03, 576.93],
  "total_ibnr": 914.38,
  "development_factors": [
    {"period": "12-24", "weighted_average": 1.4848, "simple_average": 1.485, "selected": 1.4848},
    {"period": "24-36", "weighted_average": 1.159, "simple_average": 1.1596, "selected": 1.159},
    {"period": "36-48", "weighted_average": 1.0571, "simple_average": 1.0571, "selected": 1.0571}
  ],
  "cumulative_development_factors": [1.8798, 1.266, 1.0923, 1.02],
  "tail_factor": 1.02
}
```

---

### `POST /api/v1/triangles/bornhuetter-ferguson`

Project ultimate losses using the Bornhuetter-Ferguson method.

**Request:**
```json
{
  "triangle": {
    "accident_years": [2020, 2021, 2022, 2023],
    "development_periods": [12, 24, 36, 48],
    "values": [
      [1000, 1500, 1750, 1850],
      [1100, 1650, 1900, null],
      [1200, 1750, null, null],
      [1300, null, null, null]
    ]
  },
  "expected_loss_ratios": [0.65, 0.65, 0.67, 0.68],
  "premiums": [2800, 3000, 3200, 3400],
  "tail_factor": 1.0
}
```

**Response:**
```json
{
  "accident_years": [2020, 2021, 2022, 2023],
  "latest_diagonal": [1850.0, 1900.0, 1750.0, 1300.0],
  "expected_ultimate": [1820.0, 1950.0, 2144.0, 2312.0],
  "percent_developed": [1.0, 0.9149, 0.7901, 0.5320],
  "bf_ibnr": [0.0, 165.71, 449.87, 1081.81],
  "bf_ultimate": [1850.0, 2065.71, 2199.87, 2381.81],
  "total_ibnr": 1697.39,
  "chain_ladder_ibnr": [0.0, 76.42, 224.03, 576.93],
  "tail_factor": 1.0
}
```

---

### `GET /api/v1/triangles/methods`

Returns available methods and guidance on when to use each.

### `GET /health`

Health check endpoint.

---

## Project Structure

```
actuarial-loss-api/
├── main.py                          # FastAPI application entry point
├── requirements.txt
├── app/
│   ├── routers/
│   │   └── triangles.py             # API route handlers
│   ├── models/
│   │   └── schemas.py               # Pydantic request/response models
│   └── services/
│       ├── chain_ladder.py          # Chain Ladder implementation
│       └── bornhuetter_ferguson.py  # Bornhuetter-Ferguson implementation
├── tests/
│   └── test_triangles.py            # 19 unit tests
└── sample_data/
    └── sample_triangles.json        # Example requests for both methods
```

---

## Running Tests

```bash
pytest tests/ -v
```

All 19 tests should pass:
- Chain Ladder accuracy and validation
- Bornhuetter-Ferguson accuracy and validation
- API endpoint structure and error handling
- Edge cases (fully developed years, tail factors, invalid inputs)

---

## Actuarial Context

This API is designed with insurance pricing practitioners in mind:

- **Cyber lines**: Sparse, immature data makes BF preferable over Chain Ladder — the a priori ELR anchors the reserve when development factors are unreliable
- **Commercial auto BI**: Slow-developing bodily injury claims require longer development tails — use tail_factor > 1.0
- **Property damage**: Fast-developing, tail_factor close to 1.0 appropriate
- **Validation**: Development factors include both weighted and simple averages so practitioners can assess stability

---

## Tech Stack

- **FastAPI** — REST API framework with automatic OpenAPI docs
- **Pydantic v2** — Request/response validation and serialisation
- **Uvicorn** — ASGI server
- **Pytest + HTTPX** — Testing

---

## Author

Bihan He — Senior Cyber Pricing Analyst & MS Data Science (UPenn)  
[LinkedIn](https://linkedin.com/in/bihanhe) · [GitHub](https://github.com/bihanhe)
