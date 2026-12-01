
import pandas as pd
import joblib

from pathlib import Path

# ==========================================
# 1. LOAD TRAINED MODEL
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

MODEL_PATH = PROJECT_ROOT / "models" / "geoland_model.pkl"

model = joblib.load(MODEL_PATH)

print("\n========== GEOLAND RISK PREDICTION ==========")

# ==========================================
# 2. GET LAND RECORD INFORMATION
# ==========================================

def get_number(message, minimum=None):
    while True:
        try:
            value = float(input(message))

            if minimum is not None and value < minimum:
                print(f"Please enter a value >= {minimum}.")
                continue

            return value

        except ValueError:
            print("Invalid input. Please enter a number.")


def get_binary(message):
    while True:
        value = input(message).strip()

        if value in ["0", "1"]:
            return int(value)

        print("Enter only 0 or 1.")


print("\nEnter the land record details:\n")

declared_area = get_number(
    "Declared land area: ",
    minimum=0.000001
)

measured_area = get_number(
    "Measured land area: ",
    minimum=0.000001
)

transfer_count = get_number(
    "Number of transfers in last 12 months: ",
    minimum=0
)

boundary_overlap = get_number(
    "Boundary overlap percentage: ",
    minimum=0
)

doc_hash_match = get_binary(
    "Document hash matches reference? (1=Yes, 0=No): "
)

owner_name_match = get_binary(
    "Owner name matches records? (1=Yes, 0=No): "
)

# ==========================================
# 3. FEATURE ENGINEERING
# ==========================================

area_mismatch_pct = (
    abs(declared_area - measured_area)
    / measured_area
) * 100

# ==========================================
# 4. PREPARE MODEL INPUT
# ==========================================

record = pd.DataFrame([{
    "declared_area": declared_area,
    "measured_area": measured_area,
    "transfer_count_12m": transfer_count,
    "boundary_overlap_pct": boundary_overlap,
    "doc_hash_match": doc_hash_match,
    "owner_name_match": owner_name_match,
    "area_mismatch_pct": area_mismatch_pct
}])

# ==========================================
# 5. PREDICT
# ==========================================

prediction = model.predict(record)[0]

risk_score = model.predict_proba(record)[0][1] * 100

# ==========================================
# 6. DISPLAY RESULT
# ==========================================

print("\n========== GEOLAND ANALYSIS RESULT ==========")

print(f"Area mismatch: {area_mismatch_pct:.2f}%")

print(f"Model risk score: {risk_score:.2f}%")

if prediction == 1:

    print("\nRESULT: FLAG FOR HUMAN REVIEW")

    print(
        "The model classified this record "
        "as suspicious."
    )

else:

    print("\nRESULT: NOT FLAGGED BY THE MODEL")

    print(
        "The model classified this record "
        "as normal."
    )

print("\nImportant:")
print(
    "This is an experimental model output, "
    "not proof of land fraud or legal ownership."
)

print("\n=============================================")
