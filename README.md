# Menstrual Phase & Ovulation Predictor

Web application that uses **mcPHASES** wearable and self-reported data to predict **menstrual cycle phase** (Menstrual, Follicular, Ovulation, Luteal), **LH surge**, **ovulation date**, and **fertile window**, and shows **phase-based mindset messages** for the day or week. It also exposes **correlation** among physiological metrics and phase.

## Disclaimer

This tool is for **informational purposes only** and is not a substitute for professional medical advice. Do not use it for contraception or fertility decisions without consulting a healthcare provider.

## Requirements

- Python 3.8+
- Dataset: mcPHASES CSVs in `mcDatasets/` only (no other data files)

## Setup

1. **Create a virtual environment (recommended):**
   ```bash
   python -m venv venv
   venv\Scripts\activate   # Windows
   # source venv/bin/activate  # macOS/Linux
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Run the pipeline** (reads only from `mcDatasets/`, writes to `data/` and `model/`):
   ```bash
   python scripts/build_features.py
   python scripts/compute_correlation.py
   python scripts/train_lh_surge_model.py
   python scripts/train_phase_model.py
   ```
   If `train_data.csv` is locked (e.g. open in Excel), build_features writes `data/train_data_new.csv` instead; close the lock and rename it to `train_data.csv`, or leave as is—the other scripts use `train_data_new.csv` when present.

## Run the application

From the project root (e.g. `Dataset/`):

```bash
python -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

Then open in a browser:

- **Web UI:** http://localhost:8000/ (or http://127.0.0.1:8000/)
- **API docs:** http://localhost:8000/docs

If port 8000 is in use, use e.g. `--port 5000` and open http://localhost:5000/

Use the form to enter daily metrics and click **Predict** to get:

- **Predicted phase** (Menstrual, Follicular, Ovulation, Luteal) and confidence  
- **Mindset for today** and **mindset for the week**  
- LH surge probability, surge yes/no, predicted ovulation date, fertile window  

The **How your metrics relate** section shows the correlation matrix from the study data.

## API

- **GET /health** — Returns `{"status": "ok", "model_loaded": true, "phase_model_loaded": true}`.
- **POST /predict** — JSON body with optional fields: same as before plus `reference_date` (YYYY-MM-DD). Response includes `surge_probability`, `surge_detected`, `predicted_ovulation_date`, `fertile_window_start`, `fertile_window_end`, and when the phase model is loaded: `phase`, `phase_confidence`, `mindset_day`, `mindset_week`.
- **GET /correlation** — Returns precomputed correlation matrix: `{"columns": [...], "matrix": [[...]]}`. Run `scripts/compute_correlation.py` first.

## Project layout

- `mcDatasets/` — mcPHASES CSV data (only data source).
- `scripts/build_features.py` — Builds daily feature matrix with phase; writes `data/train_data.csv` (or `train_data_new.csv` if target is locked).
- `scripts/compute_correlation.py` — Computes correlation from train data; writes `data/correlation_matrix.json`.
- `scripts/train_lh_surge_model.py` — Trains LH-surge classifier; saves `model/lh_surge_model.joblib`, `model/scaler.joblib`, `model/config.json`.
- `scripts/train_phase_model.py` — Trains phase classifier; saves `model/phase_model.joblib`, `model/phase_scaler.joblib`, `model/phase_config.json`.
- `backend/` — FastAPI app (`main.py`), ovulation logic (`ovulation.py`), mindset messages (`mindset_messages.py`).
- `frontend/` — Static UI (phase, mindset, correlation section).
- `data/` — Generated `train_data.csv`, `correlation_matrix.json`.
- `model/` — Saved models and configs.

## Limitations

- Models are trained on mcPHASES; performance may differ on other devices or populations.
- Missing or low-quality device data is imputed; results are estimates only.
