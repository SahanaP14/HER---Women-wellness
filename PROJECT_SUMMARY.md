# Menstrual Phase & Ovulation Predictor — Project Summary

One-page documentation of what was built and how it works.

---

## What It Is

A **web application** that:

- Predicts **menstrual cycle phase** (Menstrual, Follicular, Ovulation, Luteal) from wearable and self-reported metrics.
- Predicts **LH surge** and derives **ovulation date** and **fertile window**.
- Shows **phase-based mindset messages** for the day and week.
- Displays **correlation** among physiological metrics and phase (from study data).

**Disclaimer:** Informational only; not a substitute for professional medical advice.

---

## Data

- **Source:** Only the **mcDatasets** folder (8 CSVs: hormones, resting_heart_rate, heart_rate_variability_details, sleep_score, sleep, computed_temperature, stress_score, height_and_weight).
- **Labels:** Phase and LH surge come from the study (hormones_and_selfreport.csv). Phase: Follicular, Fertility→Ovulation, Luteal, Menstrual.
- **At prediction time:** The app uses **16 physiological features** only (no hormones). User enters or system fills: resting_hr, hrv_rmssd_mean, sleep scores, temperature, stress, height, weight, day_in_study.

---

## Pipeline (Run Once or After Data Change)

| Step | Script | Input | Output |
|------|--------|--------|--------|
| 1 | `scripts/build_features.py` | mcDatasets (8 CSVs) | `data/train_data.csv` (or `train_data_new.csv`) |
| 2 | `scripts/compute_correlation.py` | train_data | `data/correlation_matrix.json` |
| 3 | `scripts/train_lh_surge_model.py` | train_data | `model/lh_surge_model.joblib`, `scaler.joblib`, `config.json` |
| 4 | `scripts/train_phase_model.py` | train_data | `model/phase_model.joblib`, `phase_scaler.joblib`, `phase_config.json` |

**Models:** Logistic Regression (binary for surge, multi-class for phase), with StandardScaler and `class_weight="balanced"`. Backend loads these via joblib; no code change needed to switch classifier.

---

## Backend

- **Stack:** FastAPI, pandas, scikit-learn, joblib.
- **Endpoints:**
  - **GET /** — Serves frontend (index.html).
  - **GET /health** — Status and `phase_model_loaded`, `phase_surge_sync`.
  - **POST /predict** — Body: 16 optional features + optional `reference_date`. Response: surge probability, surge_detected, ovulation date, fertile window, **phase**, phase_confidence, **mindset_day**, **mindset_week**.
  - **GET /correlation** — Returns precomputed correlation matrix (columns + matrix).
- **Logic:** Phase and LH surge are kept consistent: if surge is detected **or** phase model predicts Ovulation with probability ≥ 0.3, the app shows phase = Ovulation and surge_detected = true. Otherwise Ovulation is never shown. Feature vectors are passed to scalers as pandas DataFrames (same column names as at fit time) to avoid sklearn warnings.

---

## Frontend

- **Stack:** Static HTML/CSS/JS; no build step.
- **UI:** Form for the 16 metrics (and reference date) → **Predict** → Result shows: predicted phase, phase confidence, mindset for today, mindset for week, LH surge probability, surge detected, ovulation date, fertile window. Section **“How your metrics relate”** fetches GET /correlation and renders a correlation table (color-coded by strength).

---

## How to Run

1. **Install:** `pip install -r requirements.txt`
2. **Pipeline (if needed):**  
   `python scripts/build_features.py`  
   `python scripts/compute_correlation.py`  
   `python scripts/train_lh_surge_model.py`  
   `python scripts/train_phase_model.py`
3. **Start app:** `python -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000`
4. **Open:** http://localhost:8000/ (or http://127.0.0.1:8000/)

If port 8000 is in use: use another port (e.g. `--port 5000`) or run `taskkill /IM python.exe /F` then start again.

---

## Project Layout (Summary)

```
mcDatasets/          # Only data source (8 CSVs)
scripts/              # build_features, compute_correlation, train_lh_surge_model, train_phase_model
data/                 # train_data.csv, train_data_new.csv, correlation_matrix.json
model/                # lh_surge_model.joblib, scaler.joblib, config.json, phase_*.joblib, phase_config.json
backend/              # main.py, ovulation.py, mindset_messages.py
frontend/             # index.html, styles.css, app.js
requirements.txt      # pandas, numpy, scikit-learn, joblib, fastapi, uvicorn, pydantic
README.md             # User-facing setup and usage
BUILD_PROCEDURE.md    # Detailed build steps
PROJECT_SUMMARY.md    # This file
```

---

## Key Design Choices

- **Phase–surge consistency:** Ovulation is shown only when surge is detected or phase model predicts Ovulation (prob ≥ 0.3); then surge_detected is set true so the UI never shows “Ovulation but no surge.”
- **No derived files as input:** Pipeline reads only mcDatasets; writes to `data/` and `model/`. Backend only reads those outputs.
- **Scaler input:** Backend passes DataFrames with feature names to the scalers to match training and avoid “X does not have valid feature names” warnings.
- **Classifier:** Logistic Regression for both surge and phase (can be swapped back to Random Forest or another sklearn-compatible classifier in the train scripts without changing the backend).

This file is the summarized plan for documentation. For step-by-step build details, see BUILD_PROCEDURE.md; for setup and API details, see README.md.
