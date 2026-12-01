
import numpy as np
import pandas as pd
from pathlib import Path

# Reproducible sample data
np.random.seed(42)

NUMBER_OF_RECORDS = 1000

records = []

for i in range(NUMBER_OF_RECORDS):

    parcel_id = f"PARCEL_{i + 1:04d}"
    owner_id = f"OWNER_{np.random.randint(1, 301):04d}"
    survey_no = f"SURVEY_{np.random.randint(100, 9999)}"

    # Generate land area
    measured_area = np.random.uniform(500, 10000)

    # Generate a difference between declared and measured area
    area_difference = np.random.normal(0, 0.03)

    # Some records contain larger area differences
    if np.random.random() < 0.12:
        area_difference = np.random.choice([-1, 1]) * np.random.uniform(0.12, 0.35)

    declared_area = measured_area * (1 + area_difference)

    # Generate other record characteristics
    transfer_count = np.random.poisson(1.5)

    boundary_overlap = np.random.exponential(1.5)
    boundary_overlap = min(boundary_overlap, 30)

    doc_hash_match = np.random.choice([0, 1], p=[0.08, 0.92])
    owner_name_match = np.random.choice([0, 1], p=[0.07, 0.93])

    # Calculate area mismatch percentage
    area_mismatch_pct = (
        abs(declared_area - measured_area)
        / measured_area
    ) * 100

    # Generate a teaching-only risk score
    risk_score = (
        2.0 * (area_mismatch_pct > 10)
        + 1.5 * (boundary_overlap > 5)
        + 1.0 * (transfer_count > 4)
        + 2.0 * (doc_hash_match == 0)
        + 1.5 * (owner_name_match == 0)
    )

    # Add some randomness to avoid perfectly deterministic labels
    risk_score += np.random.normal(0, 1.0)

    suspicious = int(risk_score >= 3.0)

    records.append({
        "parcel_id": parcel_id,
        "owner_id": owner_id,
        "survey_no": survey_no,
        "declared_area": round(declared_area, 2),
        "measured_area": round(measured_area, 2),
        "transfer_count_12m": transfer_count,
        "boundary_overlap_pct": round(boundary_overlap, 2),
        "doc_hash_match": doc_hash_match,
        "owner_name_match": owner_name_match,
        "suspicious": suspicious
    })


# Convert records into a DataFrame
df = pd.DataFrame(records)

# Save dataset
output_path = Path(__file__).resolve().parents[2] / "data" / "raw" / "land_records.csv"
output_path.parent.mkdir(parents=True, exist_ok=True)

df.to_csv(output_path, index=False)

print("GeoLand sample dataset created successfully!")
print("Total records:", len(df))
print("Suspicious sample records:", df["suspicious"].sum())
print("Normal sample records:", (df["suspicious"] == 0).sum())
print("Dataset saved at:", output_path)
print("\nFirst five records:")
print(df.head())
