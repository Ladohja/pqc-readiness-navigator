# PQC Readiness Navigator

Streamlit readiness-assessment prototype using only the supplied research-derived SME and Enterprise PQC migration frameworks.

## Run

```powershell
python -m pip install -r requirements.txt
streamlit run app.py
```

Framework source content, derived questions, scoring labels, and score helpers are in `framework_data.py`. Recommendations are the lowest-rated source actions in the weakest phase.
