"""Streamlit dashboard for the Robot Controller Power Module Digital Twin."""
from pathlib import Path
import sys

# Support direct `streamlit run app.py` execution from a fresh VS Code checkout.
SOURCE_DIR = Path(__file__).parent / "src"
if str(SOURCE_DIR) not in sys.path:
    sys.path.insert(0, str(SOURCE_DIR))

import plotly.graph_objects as go
import streamlit as st
from robot_power_twin import PowerModuleTwin, SimulationConfig

st.set_page_config(page_title="Robot Power Twin", page_icon="⚡", layout="wide")
st.title("⚡ Robot Controller Power Module Digital Twin")
st.caption("Physics-informed trade study for converter, EMI, thermal, and cabinet-integration constraints.")

with st.sidebar:
    st.header("Operating envelope")
    load = st.slider("Peak axis load (A)", 8.0, 55.0, 38.0, 0.5)
    bus = st.slider("DC bus voltage (V)", 36.0, 56.0, 48.0, 0.5)
    ambient = st.slider("Cabinet ambient (°C)", 15.0, 55.0, 30.0, 1.0)
    frequency = st.slider("Switching frequency (kHz)", 40.0, 160.0, 80.0, 5.0)
    profile = st.selectbox("Robot motion profile", ["precise", "cycle", "peak"], index=1)
    airflow = st.slider("Cabinet airflow factor", 0.3, 1.5, 1.0, 0.05)
    filtering = st.slider("EMI filter quality", 0.3, 1.5, 1.0, 0.05)
    fault = st.selectbox("Inject fault", ["none", "low_bus", "fan_degraded", "filter_degraded"])

result = PowerModuleTwin().simulate(SimulationConfig(bus_voltage_v=bus, ambient_c=ambient,
    switching_khz=frequency, load_peak_a=load, profile=profile, airflow_factor=airflow,
    filter_quality=filtering, fault=fault))
s, d = result.samples, result.summary
cols = st.columns(5)
for col, label, value in zip(cols, ["Peak output", "Mean efficiency", "Peak junction", "EMI margin", "Thermal headroom"], [f"{d['peak_power_kw']:.2f} kW", f"{d['mean_efficiency_pct']:.1f}%", f"{d['peak_junction_c']:.1f} °C", f"{d['minimum_emi_margin_dbuv']:.1f} dBµV", f"{d['thermal_headroom_c']:.1f} °C"]):
    col.metric(label, value)

if d["final_state"] == "TRIP": st.error("Thermal trip predicted. Reduce load or improve cooling.")
elif d["final_state"] == "DERATE": st.warning("Thermal derating predicted in this operating envelope.")
else: st.success("Nominal operation predicted for this simulation window.")

def line_chart(title, fields, y_title):
    fig = go.Figure()
    for field, label, color in fields:
        fig.add_trace(go.Scatter(x=s.time_s, y=s[field], name=label, line=dict(color=color, width=2)))
    fig.update_layout(title=title, xaxis_title="Time (s)", yaxis_title=y_title, height=310, margin=dict(l=10,r=10,t=45,b=10), template="plotly_dark")
    st.plotly_chart(fig, use_container_width=True)

left, right = st.columns(2)
with left: line_chart("Robot duty cycle", [("load_a", "Axis load", "#5ce6d6"), ("bus_v", "DC bus", "#b8ff4e")], "A / V")
with right: line_chart("Power conversion and thermal response", [("output_power_w", "Output power", "#b8ff4e"), ("loss_w", "Converter loss", "#ffbd59"), ("junction_c", "Junction", "#ff6f61")], "W / °C")
left, right = st.columns(2)
with left: line_chart("Power quality", [("ripple_mv_pp", "Ripple p-p", "#ffbd59"), ("emi_margin_dbuv", "EMI margin", "#a989ff")], "mV / dBµV")
with right:
    st.subheader("Model assumptions")
    st.markdown("- Synchronous 48 V buck stage with load-dependent conduction and switching loss.\n- Lumped first-order junction-to-ambient thermal RC network.\n- Ripple and EMI indicators are comparative estimates for design trade studies.\n- Use hardware measurement and validated component data before product decisions.")

st.download_button("Download simulation CSV", s.to_csv(index=False), "power_twin_run.csv", "text/csv")
