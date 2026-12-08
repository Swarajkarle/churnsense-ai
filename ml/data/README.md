# ChurnSense AI — Machine Learning Data Directory

This directory contains dataset resources used for training, benchmarking, and demonstrating the **ChurnSense AI** customer churn prediction models.

---

## 1. Synthetic Demonstration Data (`synthetic/`)

- **Files:**
  - `ml/data/synthetic/demo.csv` (2,000 synthetic records, 21 columns, 10.0% `Churn=Yes`)
  - `ml/data/synthetic/demo_customers.csv` (1,500 synthetic records, 21 columns, 9.6% `Churn=Yes`)
- **Origin & Nature:**
  - These datasets are **100% synthetic and programmatically generated** using `scripts/generate_demo_data.py`.
  - They do **NOT** contain, represent, or derive from real customer or corporate records.
  - The schema is inspired by the public IBM Telco Customer Churn dataset, while values and labels are generated using parametric distributions and an artificial logistic churn function.
- **Redistribution:**
  - Fully safe for open-source distribution and offline testing.

To generate a new synthetic demonstration dataset of arbitrary size, execute:
```bash
python scripts/generate_demo_data.py --rows 2500 --output ml/data/synthetic/demo_custom.csv
```

---

## 2. Benchmark & Raw Datasets (`raw/`)

- By design, raw third-party datasets or proprietary customer data placed in `raw/` are excluded from Git via `.gitignore` to protect privacy and respect third-party licensing.
- **Recommended Public Benchmark:**
  - **IBM Telco Customer Churn Dataset** (available publicly on Kaggle):
    Users wishing to benchmark the pipeline against public tabular datasets can download `WA_Fn-UseC_-Telco-Customer-Churn.csv` from Kaggle and place it in `ml/data/raw/` or upload it through the web dashboard.
- **Data Privacy Policy:**
  - Never commit real customer PII (names, credit cards, real phone numbers, or corporate emails) to version control.
