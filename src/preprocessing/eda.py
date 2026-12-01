
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

from pathlib import Path

# -----------------------------------------
# 1. Define project paths
# -----------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_PATH = PROJECT_ROOT / "data" / "raw" / "land_records.csv"
REPORT_PATH = PROJECT_ROOT / "reports"
PLOT_PATH = REPORT_PATH / "plots"

REPORT_PATH.mkdir(parents=True, exist_ok=True)
PLOT_PATH.mkdir(parents=True, exist_ok=True)

# -----------------------------------------
# 2. Load dataset
# -----------------------------------------

df = pd.read_csv(DATA_PATH)

print("\n========== GEOLAND DATASET ==========")

print("\nFirst five records:")
print(df.head())

print("\nDataset shape:")
print(df.shape)

print("\nColumn information:")
df.info()

# -----------------------------------------
# 3. Check missing values
# -----------------------------------------

print("\n========== MISSING VALUES ==========")

print(df.isnull().sum())

# -----------------------------------------
# 4. Check duplicate records
# -----------------------------------------

print("\n========== DUPLICATE RECORDS ==========")

print("Duplicate rows:", df.duplicated().sum())

print(
    "Duplicate parcel IDs:",
    df["parcel_id"].duplicated().sum()
)

# -----------------------------------------
# 5. Statistical summary
# -----------------------------------------

print("\n========== STATISTICAL SUMMARY ==========")

print(df.describe())

# -----------------------------------------
# 6. Feature engineering
# -----------------------------------------

df["area_mismatch_pct"] = (
    abs(df["declared_area"] - df["measured_area"])
    / df["measured_area"].replace(0, np.nan)
) * 100

print("\n========== AREA MISMATCH ==========")

print(df["area_mismatch_pct"].describe())

# -----------------------------------------
# 7. Class distribution
# -----------------------------------------

print("\n========== CLASS DISTRIBUTION ==========")

class_counts = df["suspicious"].value_counts().sort_index()

print(class_counts)

print("\nClass percentages:")
print(df["suspicious"].value_counts(normalize=True) * 100)

# -----------------------------------------
# 8. Correlation analysis
# -----------------------------------------

numeric_df = df.select_dtypes(include=np.number)

correlation = numeric_df.corr()

print("\n========== CORRELATION MATRIX ==========")

print(correlation)

# -----------------------------------------
# 9. Plot class distribution
# -----------------------------------------

plt.figure(figsize=(7, 5))

sns.countplot(
    data=df,
    x="suspicious"
)

plt.title("GeoLand - Normal vs Suspicious Records")
plt.xlabel("Record Class (0 = Normal, 1 = Suspicious)")
plt.ylabel("Number of Records")

plt.tight_layout()
plt.savefig(PLOT_PATH / "class_distribution.png")
plt.show()

# -----------------------------------------
# 10. Plot area mismatch distribution
# -----------------------------------------

plt.figure(figsize=(8, 5))

sns.histplot(
    data=df,
    x="area_mismatch_pct",
    hue="suspicious",
    bins=30,
    kde=True
)

plt.title("Land Area Mismatch Distribution")
plt.xlabel("Area Mismatch Percentage")
plt.ylabel("Number of Records")

plt.tight_layout()
plt.savefig(PLOT_PATH / "area_mismatch.png")
plt.show()

# -----------------------------------------
# 11. Plot correlation heatmap
# -----------------------------------------

plt.figure(figsize=(10, 7))

sns.heatmap(
    correlation,
    annot=True,
    cmap="coolwarm",
    fmt=".2f"
)

plt.title("GeoLand Feature Correlation")

plt.tight_layout()
plt.savefig(PLOT_PATH / "correlation_heatmap.png")
plt.show()

# -----------------------------------------
# 12. Save processed dataset
# -----------------------------------------

PROCESSED_PATH = (
    PROJECT_ROOT / "data" / "processed" / "land_records_processed.csv"
)

PROCESSED_PATH.parent.mkdir(parents=True, exist_ok=True)

df.to_csv(PROCESSED_PATH, index=False)

# -----------------------------------------
# 13. Save text summary
# -----------------------------------------

summary = f"""
GEOLAND - EDA SUMMARY

Total records: {len(df)}

Total columns before feature engineering: 10

Missing values: {df.isnull().sum().sum()}

Duplicate rows: {df.duplicated().sum()}

Duplicate parcel IDs: {df['parcel_id'].duplicated().sum()}

Normal records: {(df['suspicious'] == 0).sum()}

Suspicious records: {(df['suspicious'] == 1).sum()}

Suspicious percentage:
{df['suspicious'].mean() * 100:.2f}%

Average area mismatch:
{df['area_mismatch_pct'].mean():.2f}%
"""

with open(REPORT_PATH / "eda_summary.txt", "w") as file:
    file.write(summary)

print("\n========== EDA COMPLETED ==========")

print("Processed dataset saved at:")
print(PROCESSED_PATH)

print("\nEDA reports saved in:")
print(REPORT_PATH)

print("\nGeoLand EDA completed successfully!")
