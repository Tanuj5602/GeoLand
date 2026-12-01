import sys
from pathlib import Path

import joblib
import pandas as pd
import streamlit as st

# --------------------------------------------------
# PROJECT PATHS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

DATA_PATH = PROJECT_ROOT / "data" / "processed" / "land_records_processed.csv"
MODEL_PATH = PROJECT_ROOT / "models" / "geoland_model.pkl"
METRICS_PATH = PROJECT_ROOT / "reports" / "model_metrics.csv"
COMPARISON_PATH = PROJECT_ROOT / "reports" / "model_comparison.csv"
CONFUSION_MATRIX_PATH = PROJECT_ROOT / "reports" / "plots" / "confusion_matrix.png"

FEATURES = [
    "declared_area",
    "measured_area",
    "transfer_count_12m",
    "boundary_overlap_pct",
    "doc_hash_match",
    "owner_name_match",
    "area_mismatch_pct",
]


# --------------------------------------------------
# AUTHENTICATION AND ROLE AUTHORIZATION
# --------------------------------------------------

if not st.session_state.get("authenticated_user"):
    st.warning("Please sign in through the GeoLand login page.")
    st.stop()

current_user = st.session_state.authenticated_user
if current_user.get("role") not in {"registrar", "survey_officer"}:
    st.error("Access restricted. AI Risk Analysis is available to registrars and survey officers.")
    st.stop()

with st.sidebar:
    st.divider()
    st.success("Authenticated")
    st.write("**User:**", current_user.get("full_name", ""))
    st.write("**Role:**", current_user.get("role", "").replace("_", " ").title())


# --------------------------------------------------
# LOAD EXISTING DATA AND MODEL (NO RETRAINING)
# --------------------------------------------------

st.title("🧠 GeoLand AI Risk Analysis")
st.caption("Machine-learning screening of land records using the existing trained GeoLand model.")

st.info(
    "This module uses a synthetic academic dataset and an existing trained model. "
    "A suspicious classification is only a signal for further human review; it is not "
    "proof of fraud, legal ownership, or document invalidity."
)

if not DATA_PATH.exists():
    st.error(f"Processed land-record dataset was not found: {DATA_PATH}")
    st.stop()

try:
    data = pd.read_csv(DATA_PATH)
except Exception as exc:
    st.error(f"Could not load the processed dataset: {exc}")
    st.stop()

required_columns = FEATURES + ["suspicious", "parcel_id"]
missing_columns = [column for column in required_columns if column not in data.columns]
if missing_columns:
    st.error("The dataset is missing required columns: " + ", ".join(missing_columns))
    st.stop()

model = None
model_error = None
if MODEL_PATH.exists():
    try:
        model = joblib.load(MODEL_PATH)
    except Exception as exc:
        model_error = str(exc)
else:
    model_error = f"Trained model file not found: {MODEL_PATH}"


# --------------------------------------------------
# DATASET OVERVIEW
# --------------------------------------------------

st.header("1. Dataset Overview")

total_records = len(data)
normal_count = int((data["suspicious"] == 0).sum())
suspicious_count = int((data["suspicious"] == 1).sum())
suspicious_pct = (suspicious_count / total_records * 100) if total_records else 0

metric1, metric2, metric3, metric4 = st.columns(4)
metric1.metric("Records Analysed", f"{total_records:,}")
metric2.metric("Normal Labels", f"{normal_count:,}")
metric3.metric("Suspicious Labels", f"{suspicious_count:,}")
metric4.metric("Suspicious Share", f"{suspicious_pct:.1f}%")

distribution = pd.DataFrame({
    "Record category": ["Normal", "Suspicious"],
    "Records": [normal_count, suspicious_count],
})
st.subheader("Dataset Class Distribution")
st.bar_chart(distribution.set_index("Record category"))

with st.expander("View dataset sample"):
    st.dataframe(data.head(20), use_container_width=True, hide_index=True)

st.caption(
    "Dataset label counts describe the supplied processed dataset. "
    "They are not counts of confirmed real-world fraud cases."
)

st.divider()


# --------------------------------------------------
# MODEL COMPARISON AND TEST METRICS
# --------------------------------------------------

st.header("2. Model Evaluation")

if COMPARISON_PATH.exists():
    try:
        comparison = pd.read_csv(COMPARISON_PATH)
        st.subheader("Cross-validation Model Comparison")
        st.dataframe(comparison, use_container_width=True, hide_index=True)
    except Exception as exc:
        st.warning(f"Could not read model comparison report: {exc}")
else:
    st.info(
        "The model comparison report is not available yet. "
        "Expected file: reports/model_comparison.csv"
    )

if METRICS_PATH.exists():
    try:
        metrics_df = pd.read_csv(METRICS_PATH)
        if not metrics_df.empty:
            st.subheader("Selected Model Test Metrics")
            row = metrics_df.iloc[0]

            selected_name = row.get("Selected Model", "Not recorded")
            st.subheader(f"**Selected model:** {selected_name}")

            metric_columns = [
                ("Accuracy", "Accuracy"),
                ("Precision", "Precision"),
                ("Recall", "Recall"),
                ("F1-score", "F1 Score"),
                ("PR-AUC", "PR AUC"),
                ("ROC-AUC", "ROC AUC"),
            ]

            metric_cols = st.columns(3)
            for index, (label, source_column) in enumerate(metric_columns):
                if source_column in metrics_df.columns and pd.notna(row[source_column]):
                    metric_cols[index % 3].metric(label, f"{float(row[source_column]):.3f}")
    except Exception as exc:
        st.warning(f"Could not read model metrics report: {exc}")
else:
    st.info(
        "The saved test-metrics report is not available. "
        "Expected file: reports/model_metrics.csv. "
        "This page will not retrain the model or invent evaluation scores."
    )


st.divider()


# --------------------------------------------------
# INDIVIDUAL RECORD RISK PREDICTION
# --------------------------------------------------

st.header("3. Individual Land Record Risk Screening")
st.write(
    "Enter the seven model input features to obtain a screening result. "
    "This prediction does not write to the database or blockchain."
)

if model is None:
    st.error(
        "Prediction is unavailable because the existing trained model could not be loaded. "
        "Check the model file before using this section."
    )
    if model_error:
        st.caption(model_error)
else:
    with st.form("geoland_ai_prediction_form"):
        col1, col2 = st.columns(2)
        with col1:
            declared_area = st.number_input(
                "Declared area (sq. m)",
                min_value=0.000001,
                value=1000.0,
                step=10.0,
            )
            measured_area = st.number_input(
                "Measured area (sq. m)",
                min_value=0.000001,
                value=1000.0,
                step=10.0,
            )
            transfer_count = st.number_input(
                "Transfers in last 12 months",
                min_value=0,
                value=0,
                step=1,
            )
            boundary_overlap = st.number_input(
                "Boundary overlap (%)",
                min_value=0.0,
                value=0.0,
                step=0.1,
            )

        with col2:
            doc_hash_match = st.selectbox(
                "Document hash matches reference?",
                options=[1, 0],
                format_func=lambda value: "Yes" if value == 1 else "No",
            )
            owner_name_match = st.selectbox(
                "Owner name matches records?",
                options=[1, 0],
                format_func=lambda value: "Yes" if value == 1 else "No",
            )
            st.caption(
                "Area mismatch percentage is calculated using the same formula "
                "as the existing prediction script."
            )

        run_prediction = st.form_submit_button(
            "Analyse Land Record",
            type="primary",
        )

    if run_prediction:
        area_mismatch_pct = (
            abs(declared_area - measured_area) / measured_area
        ) * 100

        prediction_input = pd.DataFrame([{
            "declared_area": declared_area,
            "measured_area": measured_area,
            "transfer_count_12m": transfer_count,
            "boundary_overlap_pct": boundary_overlap,
            "doc_hash_match": doc_hash_match,
            "owner_name_match": owner_name_match,
            "area_mismatch_pct": area_mismatch_pct,
        }], columns=FEATURES)

        try:
            prediction = int(model.predict(prediction_input)[0])
            risk_score = float(model.predict_proba(prediction_input)[0][1]) * 100

            st.subheader("Prediction Result")
            result_col1, result_col2 = st.columns(2)
            result_col1.metric("Model risk score", f"{risk_score:.2f}%")
            result_col2.metric("Area mismatch", f"{area_mismatch_pct:.2f}%")

            if prediction == 1:
                st.warning("FLAG FOR HUMAN REVIEW — the model classified this record as suspicious.")
            else:
                st.success("NOT FLAGGED BY THE MODEL — the model classified this record as normal.")

            st.caption(
                "The risk score is the model's estimated probability for the suspicious class, "
                "not a verified probability of actual fraud."
            )
        except Exception as exc:
            st.error(f"Prediction could not be completed: {exc}")


# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.divider()
st.caption(
    "GeoLand | Experimental AI screening | Existing trained model | "
    "Synthetic dataset | Human review required"
)
