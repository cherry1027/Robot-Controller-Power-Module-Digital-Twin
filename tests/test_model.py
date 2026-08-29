from robot_power_twin import PowerModuleTwin, SimulationConfig


def test_nominal_run_has_expected_columns_and_headroom():
    result = PowerModuleTwin().simulate(SimulationConfig(duration_s=2.0))
    assert len(result.samples) == 1000
    assert {"load_a", "junction_c", "emi_margin_dbuv"}.issubset(result.samples.columns)
    assert result.summary["peak_power_kw"] > 0
    assert result.summary["thermal_headroom_c"] > 0


def test_degraded_airflow_increases_temperature():
    twin = PowerModuleTwin()
    nominal = twin.simulate(SimulationConfig(duration_s=20.0, load_peak_a=50.0))
    degraded = twin.simulate(SimulationConfig(duration_s=20.0, load_peak_a=50.0, fault="fan_degraded"))
    assert degraded.summary["peak_junction_c"] > nominal.summary["peak_junction_c"]


def test_low_bus_fault_reduces_output_power():
    twin = PowerModuleTwin()
    nominal = twin.simulate(SimulationConfig(duration_s=1.0))
    low_bus = twin.simulate(SimulationConfig(duration_s=1.0, fault="low_bus"))
    assert low_bus.summary["peak_power_kw"] < nominal.summary["peak_power_kw"]
