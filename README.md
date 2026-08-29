# Robot Controller Power Module Digital Twin

A Python-based digital twin for a compact robot-controller power stage. It supports architecture trade studies across robot duty cycles, converter losses, thermal limits, EMI/ripple indicators, fault injection, and cabinet airflow.

## Dashboard preview

![Robot Controller Power Module Digital Twin dashboard](assets/dashboard-preview.jpeg)

## Why it is a stronger master's project

The project separates a **physics-informed simulation core** from the visual dashboard. This makes model assumptions testable, supports design-space exploration, and allows later validation with laboratory data or Simulink reference models.

## Project structure

```
app.py                       Streamlit dashboard
src/robot_power_twin/model.py  Electrical, thermal, EMI model
tests/test_model.py          Automated physics/regression checks
outputs/robot-power-twin.html Original front-end prototype
```

## Run in VS Code

Open the integrated terminal in VS Code and run:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
streamlit run app.py
```

Use the URL printed by Streamlit, or open it with VS Code's Simple Browser. Run validation tests with:

```bash
pytest
```

## Model scope

- Synchronous 48 V converter with load/frequency-dependent losses
- First-order junction-to-ambient thermal RC network
- Comparative switching-ripple and conducted-EMI indicators
- Robot duty-cycle profiles: precise, cycle, peak
- Fault injection: low bus, degraded fan, degraded filter

Values are illustrative engineering-model outputs, not a validation substitute for hardware testing.
