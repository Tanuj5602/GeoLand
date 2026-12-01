
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import joblib

from pathlib import Path

from sklearn.model_selection import (
    train_test_split,
    StratifiedKFold,
    cross_val_score
)

from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier

from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    average_precision_score,
    roc_auc_score,
    accuracy_score,
    precision_score,
    recall_score,
    f1_score
)

# ==========================================
# 1. PROJECT PATHS
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "land_records_processed.csv"
)

MODEL_PATH = PROJECT_ROOT / "models"
REPORT_PATH = PROJECT_ROOT / "reports"
PLOT_PATH = REPORT_PATH / "plots"

MODEL_PATH.mkdir(parents=True, exist_ok=True)
REPORT_PATH.mkdir(parents=True, exist_ok=True)
PLOT_PATH.mkdir(parents=True, exist_ok=True)

# ==========================================
# 2. LOAD DATASET
# ==========================================

df = pd.read_csv(DATA_PATH)

print("\n========== GEOLAND ML TRAINING ==========")

print("Dataset shape:", df.shape)

# ==========================================
# 3. SELECT FEATURES AND TARGET
# ==========================================

features = [
    "declared_area",
    "measured_area",
    "transfer_count_12m",
    "boundary_overlap_pct",
    "doc_hash_match",
    "owner_name_match",
    "area_mismatch_pct"
]

X = df[features]
y = df["suspicious"]

print("\nFeatures selected:")
print(features)

print("\nTarget distribution:")
print(y.value_counts())

# ==========================================
# 4. SPLIT DATASET
# ==========================================

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=42,
    stratify=y
)

print("\nTraining records:", len(X_train))
print("Testing records:", len(X_test))

print("\nTraining class distribution:")
print(y_train.value_counts())

print("\nTesting class distribution:")
print(y_test.value_counts())

# ==========================================
# 5. DEFINE MODELS
# ==========================================

models = {

    "Logistic Regression": Pipeline([
        ("scaler", StandardScaler()),
        ("model", LogisticRegression(
            class_weight="balanced",
            max_iter=2000,
            random_state=42
        ))
    ]),

    "Decision Tree": DecisionTreeClassifier(
        class_weight="balanced",
        max_depth=5,
        min_samples_leaf=5,
        random_state=42
    ),

    "Random Forest": RandomForestClassifier(
        n_estimators=300,
        max_depth=8,
        min_samples_leaf=3,
        class_weight="balanced",
        random_state=42,
        n_jobs=-1
    )
}

# ==========================================
# 6. CROSS-VALIDATION ON TRAINING DATA
# ==========================================

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42
)

cv_results = []

print("\n========== CROSS VALIDATION ==========")

for name, model in models.items():

    scores = cross_val_score(
        model,
        X_train,
        y_train,
        cv=cv,
        scoring="average_precision",
        n_jobs=-1
    )

    mean_score = scores.mean()

    cv_results.append({
        "Model": name,
        "Mean CV Average Precision": mean_score
    })

    print(
        f"{name}: "
        f"{mean_score:.4f}"
    )

# ==========================================
# 7. SELECT MODEL USING CV RESULTS
# ==========================================

cv_df = pd.DataFrame(cv_results)

best_model_name = cv_df.loc[
    cv_df["Mean CV Average Precision"].idxmax(),
    "Model"
]

best_model = models[best_model_name]

print("\nBest model based on training CV:")
print(best_model_name)

# ==========================================
# 8. TRAIN SELECTED MODEL
# ==========================================

best_model.fit(X_train, y_train)

print("\nModel training completed!")

# ==========================================
# 9. TEST MODEL
# ==========================================

y_pred = best_model.predict(X_test)

y_probability = best_model.predict_proba(X_test)[:, 1]

accuracy = accuracy_score(y_test, y_pred)

precision = precision_score(
    y_test,
    y_pred,
    zero_division=0
)

recall = recall_score(
    y_test,
    y_pred,
    zero_division=0
)

f1 = f1_score(
    y_test,
    y_pred,
    zero_division=0
)

pr_auc = average_precision_score(
    y_test,
    y_probability
)

roc_auc = roc_auc_score(
    y_test,
    y_probability
)

# ==========================================
# 10. PRINT PERFORMANCE
# ==========================================

print("\n========== MODEL PERFORMANCE ==========")

print("Selected model:", best_model_name)
print(f"Accuracy:  {accuracy:.4f}")
print(f"Precision: {precision:.4f}")
print(f"Recall:    {recall:.4f}")
print(f"F1-score:  {f1:.4f}")
print(f"PR-AUC:    {pr_auc:.4f}")
print(f"ROC-AUC:   {roc_auc:.4f}")

print("\nClassification Report:")

print(
    classification_report(
        y_test,
        y_pred,
        zero_division=0
    )
)

# ==========================================
# 11. CONFUSION MATRIX
# ==========================================

cm = confusion_matrix(y_test, y_pred)

plt.figure(figsize=(7, 5))

sns.heatmap(
    cm,
    annot=True,
    fmt="d",
    cmap="Blues",
    xticklabels=["Normal", "Suspicious"],
    yticklabels=["Normal", "Suspicious"]
)

plt.title("GeoLand - Confusion Matrix")
plt.xlabel("Predicted Class")
plt.ylabel("Actual Class")

plt.tight_layout()

plt.savefig(
    PLOT_PATH / "confusion_matrix.png"
)

plt.show()

# ==========================================
# 12. SAVE CROSS-VALIDATION RESULTS
# ==========================================

cv_df.to_csv(
    REPORT_PATH / "model_comparison.csv",
    index=False
)

# ==========================================
# 13. SAVE MODEL
# ==========================================

joblib.dump(
    best_model,
    MODEL_PATH / "geoland_model.pkl"
)

# ==========================================
# 14. SAVE TEST METRICS
# ==========================================

metrics = pd.DataFrame([{
    "Selected Model": best_model_name,
    "Accuracy": accuracy,
    "Precision": precision,
    "Recall": recall,
    "F1 Score": f1,
    "PR AUC": pr_auc,
    "ROC AUC": roc_auc
}])

metrics.to_csv(
    REPORT_PATH / "model_metrics.csv",
    index=False
)

print("\n========== GEOLAND ML COMPLETED ==========")

print("Saved model:")
print(MODEL_PATH / "geoland_model.pkl")

print("\nSaved comparison:")
print(REPORT_PATH / "model_comparison.csv")

print("\nSaved metrics:")
print(REPORT_PATH / "model_metrics.csv")

print("\nSaved confusion matrix:")
print(PLOT_PATH / "confusion_matrix.png")
