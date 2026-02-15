# How the Menstrual Phase Web App Was Built

This document describes the full procedure used to build the Menstrual Phase & Ovulation Predictor: data source, pipeline, backend, frontend, and run steps.

---

## 1. Goals

- **Data**: Use only mcDatasets CSV files (no other data sources).
- **Pipeline**: (1) Build features → (2) Compute correlation → (3) Train models (LH surge + phase).
- **Outputs**: Predict menstrual phase (Menstrual, Follicular, Ovulation, Luteal), show phase-based mindset messages, expose correlation of physiological metrics, and keep existing LH surge / ovulation / fertile window.

---

## 2. Data Source (mcDatasets Only)

All input data comes from these 8 files in `mcDatasets/`:

| # | File |
|---|------|
| 1 | `hormones_and_selfreport.csv` — lh, lh_surge, **phase**, stress (self-report) |
| 2 | `resting_heart_rate.csv` |
| 3 | `heart_rate_variability_details.csv` |
| 4 | `sleep_score.csv` |
| 5 | `sleep.csv` |
| 6 | `computed_temperature.csv` |
| 7 | `stress_score.csv` |
| 8 | `height_and_weight.csv` |

The hormones file already has a **phase** column: Follicular, Fertility, Luteal, Menstrual. Everything else is derived from these files.

---

## 3. Step 1: Build Features

**Script:** `scripts/build_features.py`

**What was done:**

1. **Load hormones**  
   - Read `hormones_and_selfreport.csv`.  
   - Keep `phase` and map **Fertility → Ovulation** for consistent labels.  
   - Compute `lh_surge` from `lh` (threshold 12) and encode stress self-report.

2. **Merge with wearables**  
   - Join hormones with resting_hr, HRV, sleep_score, sleep, temperature, stress_score, height_and_weight on `(id, study_interval, day_in_study)` (or `id` for height/weight).  
   - One row per (id, study_interval, day_in_study) with lh, lh_surge, **phase**, stress_self_report, and all wearable features.

3. **Impute and clean**  
   - Drop rows with missing `lh`.  
   - Fill missing numeric features with column median.

4. **Write**  
   - Save to `data/train_data.csv`.  
   - If that file is locked (e.g. open in Excel), save to `data/train_data_new.csv` and print a message.

**Run:**

```bash
python scripts/build_features.py
```

**Output:** `data/train_data.csv` (or `train_data_new.csv`) with columns including `phase`.

---

## 4. Step 2: Compute Correlation

**Script:** `scripts/compute_correlation.py` (new file)

**What was done:**

1. **Read**  
   - `data/train_data.csv` (or `data/train_data_new.csv` if present).

2. **Numeric matrix**  
   - Use the same 16 feature columns as the models (resting_hr, hrv_rmssd_mean, sleep_*, etc., day_in_study).  
   - Encode **phase** as ordinal: Menstrual=0, Follicular=1, Ovulation=2, Luteal=3 (missing phase filled with median code).

3. **Correlation**  
   - Compute pairwise correlation with `pandas.DataFrame.corr()`.

4. **Write**  
   - Save to `data/correlation_matrix.json` as `{"columns": [...], "matrix": [[...]]}`.

**Run:**

```bash
python scripts/compute_correlation.py
```

**Output:** `data/correlation_matrix.json`.

---

## 5. Step 3: Train Models

### 5a. LH surge model (existing script)

**Script:** `scripts/train_lh_surge_model.py`

- Reads `data/train_data.csv` (or `train_data_new.csv` if present).  
- Uses the same 16 feature columns; target is `lh_surge` (binary).  
- Trains a Random Forest with StandardScaler, saves:  
  - `model/lh_surge_model.joblib`  
  - `model/scaler.joblib`  
  - `model/config.json` (feature_columns, feature_medians, surge threshold)

**Run:**

```bash
python scripts/train_lh_surge_model.py
```

### 5b. Phase model (new script)

**Script:** `scripts/train_phase_model.py` (new file)

**What was done:**

1. **Read**  
   - `data/train_data.csv` (or `train_data_new.csv`).

2. **Filter**  
   - Drop rows with missing or empty `phase`.

3. **Encode**  
   - Use same 16 feature columns.  
   - Encode `phase` with `sklearn.preprocessing.LabelEncoder` (string labels → 0,1,2,3).

4. **Train**  
   - Random Forest (multi-class, class_weight="balanced"), StandardScaler.  
   - Stratified train/validation split.

5. **Save**  
   - `model/phase_model.joblib`  
   - `model/phase_scaler.joblib`  
   - `model/phase_label_encoder.joblib`  
   - `model/phase_config.json` (feature_columns, phase_labels, feature_medians)

**Run:**

```bash
python scripts/train_phase_model.py
```

**Output:** Phase classifier and config in `model/`.

---

## 6. Backend Changes

**Files:** `backend/main.py`, new `backend/mindset_messages.py`

### 6a. Mindset messages (new file)

**File:** `backend/mindset_messages.py`

- Dictionary mapping each phase (Menstrual, Follicular, Ovulation, Luteal) to:
  - `mindset_day` — short message for the day  
  - `mindset_week` — short message for the week  
- Messages are supportive and non-medical.  
- Function `get_mindset(phase)` returns `{"mindset_day": "...", "mindset_week": "..."}`.

### 6b. Main API (`backend/main.py`)

**Startup:**

- Load existing: `model/lh_surge_model.joblib`, `model/scaler.joblib`, `model/config.json`.  
- If present: load `model/phase_model.joblib`, `model/phase_scaler.joblib`, `model/phase_config.json`.  
- No training at startup; only load artifacts.

**POST /predict (extended):**

- Keep existing behaviour: build feature vector from request (or medians), run LH surge model → surge_probability, surge_detected, predicted_ovulation_date, fertile_window_start/end.  
- If phase model is loaded:  
  - Run same feature vector through phase model → predicted class index.  
  - Map index to phase name using `phase_config["phase_labels"]`.  
  - Compute confidence (max probability).  
  - Call `get_mindset(phase)` and add to response.  
- Response now includes:  
  - `phase`, `phase_confidence`, `mindset_day`, `mindset_week` (when phase model is loaded).

**GET /correlation (new):**

- Read `data/correlation_matrix.json` and return its contents as JSON.  
- If file missing → 404.

**GET /health (updated):**

- Response includes `phase_model_loaded: true/false`.

---

## 7. Frontend Changes

**Files:** `frontend/index.html`, `frontend/app.js`, `frontend/styles.css`

### 7a. HTML (`index.html`)

- Title and header updated to “Menstrual Phase & Ovulation Predictor”.  
- In the result section, added:  
  - Predicted phase (badge)  
  - Phase confidence  
  - Mindset for today (paragraph)  
  - Mindset for the week (paragraph)  
- Existing result items kept: LH surge probability, surge detected, ovulation date, fertile window.  
- New section “How your metrics relate”:  
  - Heading, short caption, container for correlation content, loading/error placeholders.

### 7b. JavaScript (`app.js`)

- **displayResult(data):**  
  - Fill phase badge, phase confidence, mindset_day, mindset_week from API response.  
  - Keep existing display for surge, ovulation, fertile window.  
- **On page load:**  
  - Call `GET /correlation`.  
  - On success: build an HTML table from `columns` and `matrix`; colour cells by correlation strength (e.g. high/mid/low/none).  
  - On error (e.g. 404): show message that user should run `compute_correlation.py`.

### 7c. CSS (`styles.css`)

- Styles for phase badge (e.g. .phase-menstrual, .phase-follicular, .phase-ovulation, .phase-luteal).  
- Styles for mindset text and result layout.  
- New section: `.correlation-section`, `.correlation-table`, and cell classes (e.g. corr-high, corr-mid, corr-low) for the correlation table.

---

## 8. Run Order (Full Procedure)

From the project root (`Dataset/`):

```bash
# 1. Build feature table from mcDatasets (includes phase)
python scripts/build_features.py

# 2. Compute correlation matrix
python scripts/compute_correlation.py

# 3. Train LH surge model
python scripts/train_lh_surge_model.py

# 4. Train phase model
python scripts/train_phase_model.py

# 5. Start the web app
python -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

Then open **http://localhost:8000/** (or http://127.0.0.1:8000/) in a browser.

If port 8000 is in use, use another port (e.g. `--port 5000`) and open http://localhost:5000/, or stop the process using the port (e.g. `netstat -ano | findstr :8000` then `taskkill /PID <pid> /F`).

---

## 9. File Summary

| Item | Action |
|------|--------|
| `scripts/build_features.py` | Updated: add phase from hormones, map Fertility→Ovulation, optional write to train_data_new.csv on lock |
| `scripts/compute_correlation.py` | New: read train data, compute correlation, write correlation_matrix.json |
| `scripts/train_phase_model.py` | New: train multi-class phase model, save phase_model, phase_scaler, phase_config |
| `scripts/train_lh_surge_model.py` | Updated: prefer train_data_new.csv when present |
| `backend/mindset_messages.py` | New: phase → mindset_day / mindset_week |
| `backend/main.py` | Updated: load phase model + correlation; extend /predict; add GET /correlation |
| `frontend/index.html` | Updated: phase, mindset, correlation section |
| `frontend/app.js` | Updated: display phase/mindset; fetch and render correlation table |
| `frontend/styles.css` | Updated: phase badge, mindset, correlation section styles |
| `data/train_data.csv` | Output of build_features (with phase column) |
| `data/train_data_new.csv` | Alternative output when train_data.csv is locked |
| `data/correlation_matrix.json` | Output of compute_correlation |
| `model/phase_*.joblib`, `model/phase_config.json` | Output of train_phase_model |
| `README.md` | Updated with new pipeline and API description |

---

## 10. Optional Notes

- **train_data.csv locked:** If `build_features.py` cannot write `train_data.csv`, it writes `train_data_new.csv`. The other scripts (compute_correlation, train_lh_surge, train_phase) were updated to use `train_data_new.csv` when it exists, so the pipeline can run without renaming.
- **Phase model optional:** If phase model files are missing, the app still runs: /predict returns phase/mindset as null/empty; /health reports phase_model_loaded: false.
- **Correlation optional:** If `correlation_matrix.json` is missing, GET /correlation returns 404; the frontend shows an error message suggesting to run `compute_correlation.py`.

This is the complete procedure used to build the Menstrual Phase Web App.
