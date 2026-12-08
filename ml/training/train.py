#!/usr/bin/env python3
"""
ChurnSense AI — Standalone Model Training & Benchmarking Pipeline

Trains, evaluates, and serializes churn prediction models from the command line
without requiring a running database server. Uses stratified K-fold CV inside
the training split and evaluates on a strictly held-out stratified test set.

Usage:
    python ml/training/train.py --data ml/data/synthetic/demo.csv --algorithm random_forest
    python ml/training/train.py --data ml/data/synthetic/demo.csv --benchmark-all
"""

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict

# Add backend directory to Python path for access to app.ml components
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.ml.training.trainer import ModelTrainer


def _print_result_summary(algorithm: str, results: Dict[str, Any]) -> None:
    cv_m = results["cv_metrics"]
    cv_std = results["cv_std"]
    test_m = next(m for m in results["metrics"] if m.get("split") == "test")

    print(f"\n==========================================")
    print(f" Algorithm: {algorithm.upper()}")
    print(f"==========================================")
    print(f"--- Stratified {results['metadata']['cv_folds']}-Fold CV (Training Split) ---")
    print(f"  ROC-AUC:   {cv_m['roc_auc']:.4f} ± {cv_std.get('roc_auc_std', 0.0):.4f}")
    print(f"  PR-AUC:    {cv_m['pr_auc']:.4f} ± {cv_std.get('pr_auc_std', 0.0):.4f}")
    print(f"  Precision: {cv_m['precision']:.4f} ± {cv_std.get('precision_std', 0.0):.4f}")
    print(f"  Recall:    {cv_m['recall']:.4f} ± {cv_std.get('recall_std', 0.0):.4f}")
    print(f"  F1 Score:  {cv_m['f1_score']:.4f} ± {cv_std.get('f1_score_std', 0.0):.4f}")

    print("\n--- Held-Out Test Split Metrics ---")
    print(f"  ROC-AUC:   {test_m['roc_auc']:.4f}")
    print(f"  PR-AUC:    {test_m['pr_auc']:.4f}")
    print(f"  Precision: {test_m['precision']:.4f}")
    print(f"  Recall:    {test_m['recall']:.4f}")
    print(f"  F1 Score:  {test_m['f1_score']:.4f}")
    print(f"  Accuracy:  {test_m['accuracy']:.4f}")
    print(f"  Training Time: {results['training_time_seconds']:.2f}s")
    print(f"  Bundle Saved:  {results['artifact_path']}")
    print("---------------------------------------")


def train_single_model(args: argparse.Namespace) -> Dict[str, Any]:
    trainer = ModelTrainer()
    results = trainer.train(
        csv_path=args.data,
        target_col=args.target,
        algorithm=args.algorithm,
        test_split=args.test_split,
        random_state=args.seed,
        preprocessing_config={
            "scale_numeric": args.scale,
            "handle_imbalance": args.imbalance,
        },
        output_dir=args.output_dir,
        cv_folds=args.cv_folds,
    )
    _print_result_summary(args.algorithm, results)
    return results


def main():
    parser = argparse.ArgumentParser(description="ChurnSense AI Model Training Pipeline")
    parser.add_argument(
        "--data",
        type=str,
        default=str(REPO_ROOT / "ml" / "data" / "synthetic" / "demo.csv"),
        help="Path to training CSV dataset",
    )
    parser.add_argument(
        "--target",
        type=str,
        default="Churn",
        help="Target column name",
    )
    parser.add_argument(
        "--algorithm",
        type=str,
        default="random_forest",
        choices=["logistic_regression", "decision_tree", "random_forest", "gradient_boosting", "xgboost"],
        help="Classification algorithm",
    )
    parser.add_argument(
        "--benchmark-all",
        action="store_true",
        help="Train and compare all 5 algorithms using CV-only model selection",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default=str(REPO_ROOT / "ml" / "models"),
        help="Directory to save trained model bundles and metadata",
    )
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    parser.add_argument("--test-split", type=float, default=0.2, help="Held-out test split fraction")
    parser.add_argument("--cv-folds", type=int, default=5, help="Stratified CV folds inside training split")
    parser.add_argument(
        "--imbalance",
        type=str,
        default="class_weight",
        choices=["none", "class_weight", "smote"],
        help="Class imbalance strategy",
    )
    parser.add_argument(
        "--scale",
        type=str,
        default="standard",
        choices=["standard", "minmax", "none"],
        help="Numeric feature scaling strategy",
    )

    args = parser.parse_args()

    if not os.path.exists(args.data):
        print(f"Error: Dataset not found at '{args.data}'.")
        print("Run 'python scripts/generate_demo_data.py' to generate synthetic data.")
        sys.exit(1)

    print(f"Loading dataset: {args.data}")

    if args.benchmark_all:
        trainer = ModelTrainer()
        bench = trainer.benchmark(
            csv_path=args.data,
            target_col=args.target,
            test_split=args.test_split,
            random_state=args.seed,
            preprocessing_config={
                "scale_numeric": args.scale,
                "handle_imbalance": args.imbalance,
            },
            output_dir=args.output_dir,
            cv_folds=args.cv_folds,
        )

        for algo, res in bench["results"].items():
            _print_result_summary(algo, res)

        print("\n" + "=" * 86)
        print(" MODEL BENCHMARK COMPARISON (Selected by CV only — never held-out test set)")
        print("=" * 86)
        print(f"{'Algorithm':<20} {'CV ROC-AUC':<11} {'CV PR-AUC':<10} {'CV F1':<8} | {'Test ROC-AUC':<12} {'Test PR-AUC':<11} {'Test F1':<8}")
        print("-" * 86)
        for algo, res in bench["results"].items():
            cv_m = res["cv_metrics"]
            test_m = next(m for m in res["metrics"] if m.get("split") == "test")
            marker = " *" if algo == bench["selected_algorithm"] else ""
            print(
                f"{algo + marker:<20} "
                f"{cv_m['roc_auc']:<11.4f} {cv_m['pr_auc']:<10.4f} {cv_m['f1_score']:<8.4f} | "
                f"{test_m['roc_auc']:<12.4f} {test_m['pr_auc']:<11.4f} {test_m['f1_score']:<8.4f}"
            )
        print("=" * 86)
        print(f"Selected winner ({bench['selection_basis']}): {bench['selected_algorithm']} (model_id={bench['selected_model_id']})")
        if bench["failures"]:
            print(f"Failed algorithms: {json.dumps(bench['failures'])}")
    else:
        train_single_model(args)


if __name__ == "__main__":
    main()
