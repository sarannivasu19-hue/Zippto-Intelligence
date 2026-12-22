"""End-to-end pipeline runner for Zippto Intelligence."""

from __future__ import annotations

from src.cleaning import clean_dataset
from src.experiment import analyze_experiment
from src.export_public import export_public_data
from src.sql_questions import run_all_questions
from src.unit_economics import compute_unit_economics


def main() -> None:
    print("1/4 Running data cleaning and audit...")
    cleaned_out = clean_dataset(save=True)
    audit = cleaned_out["audit"]
    print(
        f"    Raw rows: {audit['raw_rows']:,} -> Cleaned delivered: {audit['final_cleaned_delivered_orders']:,} "
        f"(UTC raw: {audit['raw_utc_rows']:,}, Duplicates removed: {audit['total_duplicate_rows_removed']:,})"
    )

    print("2/4 Computing unit economics and store-night allocations...")
    ue_out = compute_unit_economics(
        cleaned_out["orders_cleaned"],
        cleaned_out["stores"],
        save=True,
    )
    print(f"    Store-nights modeled: {len(ue_out['store_nights'])} (zero-order: {int(ue_out['store_nights']['is_zero_order_night'].sum())})")

    print("3/4 Running experiment statistical analysis...")
    exp_out = analyze_experiment(
        ue_out["orders_enriched"],
        cleaned_out["customers"],
        cleaned_out["experiment"],
        save=True,
    )
    eff = exp_out["summary"]["effects"]["night_orders_per_user"]
    print(
        f"    Night orders/user: free_delivery={eff['treat_mean']:.4f}, control={eff['ctrl_mean']:.4f}, "
        f"lift={eff['rel_lift_pct']:.2f}% (p={eff['p_value']:.4e})"
    )

    print("4/4 Executing all 12 DuckDB SQL queries...")
    answers = run_all_questions(save=True)
    for a in answers:
        print(f"    {a['question_id']}: {a['answer_summary']}")

    print("5/5 Exporting anonymized public datasets...")
    pub = export_public_data()
    print(f"    Public aggregated rows: {pub}")

    print("Pipeline complete.")


if __name__ == "__main__":
    main()
