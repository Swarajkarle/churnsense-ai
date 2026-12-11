# ChurnSense AI

> **AI-Powered Customer Churn Intelligence & Retention Platform**

[![CI](https://github.com/Swarajkarle/churnsense-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/Swarajkarle/churnsense-ai/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-green.svg)](https://python.org)
[![Next.js](https://img.shields.io/badge/Next.js-14-black.svg)](https://nextjs.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111-teal.svg)](https://fastapi.tiangolo.com)

ChurnSense AI is a full-stack platform that predicts **which customers are likely to leave**, explains **why**, and recommends **what to do about it**. Upload a tabular customer dataset, benchmark five classification models without data leakage, then score customers one at a time or in bulk with SHAP explanations.

---

## Contents

- [Highlights](#highlights)
- [Architecture](#architecture)
- [ML Workflow](#ml-workflow)
- [Quick Start](#quick-start)
- [Local Development](#local-development)
- [API Usage](#api-usage)
- [Testing and CI](#testing-and-ci)
- [Dataset](#dataset)
- [License](#license)

---

## Highlights

| Area | What it does |
|---|---|
| **Leakage-free training** | Test set held out before any preprocessing; a fresh pipeline is fitted in every CV fold |
| **Honest model selection** | The winner is chosen from cross-validation metrics only, never from the test set |
| **Explainable predictions** | SHAP (Tree / Linear explainers, with a fallback) behind individual predictions |
| **Actionable output** | Risk tiers and retention recommendations from rules and SHAP factors |
| **Reproducibility** | Fixed seeds, versioned artifact bundles and dataset SHA-256 hashes |
| **Production-style stack** | Async FastAPI, PostgreSQL, Alembic migrations, JWT auth, Docker Compose and CI |

---

## Architecture

```mermaid
flowchart TD
    U[User Browser] --> F["Next.js 14 Frontend<br/>TypeScript, Tailwind CSS, TanStack Query, Zustand"]
    F -->|"REST /api/v1 + JWT"| B["FastAPI Backend<br/>Python 3.11, async SQLAlchemy 2.x, Alembic"]
    B --> S[Service Layer]
    B --> M[ML Layer]
    S --> DB[("PostgreSQL 15<br/>14-table schema")]
    M --> A[("Joblib artifact bundles<br/>+ metadata JSON")]
```

### Services (`backend/app/services/`)

| Service | Responsibility |
|---|---|
| `DatasetService` | CSV validation, column profiling, quality scoring |
| `TrainingService` | Async training orchestration and metric persistence |
| `PredictionService` | Bundled inference, risk tiering, SHAP and rules |
| `RetentionRecommendationEngine` | Recommendations from rules and SHAP factors |
| `AnalyticsService` | Organization-scoped KPIs, trends and segments |
| `ReportService` | Structured JSON report generation |

### ML layer (`backend/app/ml/`)

| Component | Responsibility |
|---|---|
| `ChurnFeatureEngineer` | Case-insensitive, deterministic features |
| `ChurnPreprocessor` | ID dropping, median/mode imputation, one-hot encoding, scaling |
| `ModelTrainer` | Stratified split, k-fold CV, imbalance handling, bundling |
| `ExplainabilityService` | SHAP TreeExplainer / LinearExplainer with fallback |

---

## ML Workflow

```mermaid
flowchart LR
    D[Dataset] --> SP{Stratified split}
    SP -->|80% train| CV["Stratified 5-fold CV<br/>Preprocess, SMOTE (optional), Model"]
    SP -->|20% test| T[Held-out evaluation]
    CV --> W[Select winner by CV]
    W --> T
    T --> AR[Artifact bundle]
```

1. **Leakage-free splitting:** a stratified test set (default 20%) is separated **before** any imputation, encoding, scaling or resampling.
2. **Stratified k-fold CV:** within the training split only, each fold (default 5) builds a fresh `Pipeline(ChurnPreprocessor -> [SMOTE] -> Estimator)`.
3. **Model selection:** with `--benchmark-all`, the winner is picked by mean CV ROC-AUC, with PR-AUC and F1 as tie-breakers.
4. **Class imbalance:** set `handle_imbalance` to `class_weight` (balanced weights / `scale_pos_weight`), `smote` (training folds only, via `imblearn`) or `none`.
5. **Reproducible artifacts:** seeds are set across Python, NumPy, splits, CV, SMOTE and every estimator.

Each run writes:

- `model_<id>.joblib`: fitted pipeline, preprocessor, estimator, 100-row transformed background sample for SHAP, and metadata
- `metadata_<id>.json`: hyperparameters, CV/train/test metrics, library versions, seed and dataset hash

**Algorithms:** `logistic_regression`, `decision_tree`, `random_forest`, `gradient_boosting`, `xgboost`

**Metrics** (CV mean ± std and held-out test): ROC-AUC, PR-AUC, Precision, Recall, F1, Accuracy and confusion matrix.

---

## Quick Start

Requires Docker and Docker Compose.

```bash
git clone https://github.com/Swarajkarle/churnsense-ai.git
cd churnsense-ai
cp .env.example .env

docker compose up -d --build   # PostgreSQL, backend (runs migrations), frontend
docker compose ps              # check status and health
docker compose down            # stop and remove containers
```

---

## Local Development

### Prerequisites

- Python 3.11 (`libomp` is required on macOS for XGBoost)
- Node.js 20+
- PostgreSQL 15 (or run it with Docker)

All command blocks below start from the repository root.

### 1. Environment

```bash
cp .env.example .env
python3.11 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r backend/requirements.txt
```

### 2. Train and benchmark models

```bash
# Single model: 5-fold CV and held-out test evaluation
python ml/training/train.py --data ml/data/synthetic/demo.csv \
  --algorithm logistic_regression --seed 42

# All five algorithms, winner selected by CV
python ml/training/train.py --data ml/data/synthetic/demo.csv \
  --benchmark-all --imbalance class_weight --seed 42
```

### 3. Backend (PostgreSQL must be running)

```bash
cd backend
../.venv/bin/alembic upgrade head
../.venv/bin/uvicorn app.main:app --reload --port 8000
```

### 4. Frontend (in a second terminal)

```bash
cd frontend
npm ci
npm run dev
```

---

## API Usage

1. **Authenticate:** `POST /api/v1/auth/register`, then `POST /api/v1/auth/login` to get an `access_token`. Refresh tokens are rejected on protected endpoints.
2. **Prepare a model:** `POST /api/v1/models/train`, then `POST /api/v1/models/{id}/activate`.
3. **Score a customer:**

```bash
curl -X POST http://localhost:8000/api/v1/predictions/customer \
  -H "Authorization: Bearer <ACCESS_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "features": {
      "tenure": 6,
      "Contract": "Month-to-month",
      "MonthlyCharges": 85.5,
      "TotalCharges": 513.0,
      "InternetService": "Fiber optic",
      "PaymentMethod": "Electronic check",
      "SeniorCitizen": 0,
      "TechSupport": "No"
    },
    "threshold": 0.5
  }'
```

| Endpoint | Purpose |
|---|---|
| `POST /api/v1/predictions/customer` | Single-customer prediction |
| `POST /api/v1/predictions/bulk` | Bulk CSV prediction (`multipart/form-data`, field `file`) |
| `GET /health` | Returns `{"status": "healthy", "version": "1.0.0"}` |

Full reference: [`docs/api/README.md`](docs/api/README.md)

---

## Testing and CI

```bash
cd backend

# Default SQLite test mode
../.venv/bin/pytest tests/ -v

# Against PostgreSQL (matches CI)
TEST_DATABASE_URL="postgresql+asyncpg://churnsense_user:changeme@localhost:5432/churnsense" \
  ../.venv/bin/pytest tests/ -v --cov=app
```

[`ci.yml`](.github/workflows/ci.yml) runs on every push and pull request:

| Job | Checks |
|---|---|
| `backend-tests` | Migrations and pytest with coverage against `postgres:15-alpine` |
| `frontend-build` | `npm ci` and `npm run build` |
| `docker-build` | Validates the Compose config and builds both images |

---

## Dataset

The bundled demo data is **100% synthetic** (no real customer records). It is generated by [`scripts/generate_demo_data.py`](scripts/generate_demo_data.py) with a 21-column schema inspired by the public IBM Telco Customer Churn dataset.

| File | Rows | `Churn=Yes` |
|---|---|---|
| `ml/data/synthetic/demo.csv` | 2,000 | 10.0% |
| `ml/data/synthetic/demo_customers.csv` | 1,500 | 9.6% |

Metrics obtained on this data show that the pipeline works; they do not indicate real-world performance. See [`ml/data/README.md`](ml/data/README.md).

---

## License

[MIT License](LICENSE). Third-party attributions are in [`ATTRIBUTIONS.md`](ATTRIBUTIONS.md).
