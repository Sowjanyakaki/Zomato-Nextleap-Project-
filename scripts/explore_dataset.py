"""Phase 1.1 — Explore Hugging Face dataset schema and print summary."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from data.loader import load_raw_dataframe  # noqa: E402
from data.preprocessor import preprocess_dataframe  # noqa: E402


def main() -> None:
    df = load_raw_dataframe()
    print("=" * 60)
    print("RAW DATASET")
    print("=" * 60)
    print(f"Rows: {len(df)}")
    print(f"Columns: {list(df.columns)}")
    print("\nNull rates (empty string counts as null):")
    for col in df.columns:
        nulls = df[col].isna().sum() + (df[col].astype(str).str.strip() == "").sum()
        print(f"  {col}: {nulls} ({100 * nulls / len(df):.1f}%)")

    print("\nSample row:")
    row = df.iloc[0]
    for k in df.columns:
        print(f"  {k}: {str(row[k])[:80]}")

    restaurants, stats = preprocess_dataframe(df)
    print("\n" + "=" * 60)
    print("AFTER PREPROCESSING")
    print("=" * 60)
    print(stats.model_dump())
    print(f"\nTop cities: ")
    from collections import Counter

    cities = Counter(r.city for r in restaurants)
    for city, count in cities.most_common(10):
        print(f"  {city}: {count}")

    if restaurants:
        r = restaurants[0]
        print(f"\nFirst Restaurant: {r.model_dump()}")


if __name__ == "__main__":
    main()
