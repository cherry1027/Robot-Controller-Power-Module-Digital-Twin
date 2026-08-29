"""Lumped-parameter electrical, thermal, and EMI model for a robot power stage.

This is an engineering exploration model: it exposes assumptions clearly and is
intended for architecture trade studies, not safety or production validation.
"""
from dataclasses import dataclass
import numpy as np
import pandas as pd


@dataclass
class SimulationConfig:
    duration_s: float = 8.0
    timestep_s: float = 0.002
    bus_voltage_v: float = 48.0
    ambient_c: float = 30.0
    switching_khz: float = 80.0
    load_peak_a: float = 38.0
    profile: str = "cycle"  # precise, cycle, peak
    airflow_factor: float = 1.0  # 1.0 is nominal cabinet airflow
    filter_quality: float = 1.0  # 1.0 is nominal common-mode / LC filtering
    fault: str = "none"  # none, low_bus, fan_degraded, filter_degraded


@dataclass
class SimulationResult:
    samples: pd.DataFrame
    summary: dict


class PowerModuleTwin:
    """Simulates a synchronous 48 V servo supply under robot duty-cycle load."""

    thermal_r_jc = 0.42      # °C/W: junction-to-case
    thermal_r_ca_nom = 1.15  # °C/W: case-to-ambient at nominal airflow
    thermal_tau_s = 18.0     # lumped thermal time constant
    junction_limit_c = 125.0

    def _duty_cycle(self, time: np.ndarray, peak: float, profile: str) -> np.ndarray:
        if profile == "precise":
            base = 0.28 + 0.12 * np.sin(2 * np.pi * time / 3.0) ** 2
        elif profile == "peak":
            base = 0.54 + 0.38 * np.maximum(0, np.sin(2 * np.pi * time / 2.1))
        else:
            base = 0.30 + 0.52 * np.maximum(0, np.sin(2 * np.pi * time / 3.2))
            base += 0.12 * (np.sin(2 * np.pi * time / 0.62) > 0)
        return np.clip(base * peak, 0.5, peak)

    @staticmethod
    def _efficiency(load_a: np.ndarray, bus_v: float, f_khz: float) -> np.ndarray:
        # Conduction loss rises with I²; switching loss rises with frequency.
        normalized = load_a / 40.0
        loss_fraction = 0.024 + 0.014 * normalized**2 + 0.0022 * (f_khz / 80.0)
        loss_fraction += 0.0012 * abs(bus_v - 48.0)
        return np.clip(1.0 - loss_fraction, 0.84, 0.975)

    def simulate(self, config: SimulationConfig) -> SimulationResult:
        if config.profile not in {"precise", "cycle", "peak"}:
            raise ValueError("profile must be precise, cycle, or peak")
        if config.fault not in {"none", "low_bus", "fan_degraded", "filter_degraded"}:
            raise ValueError("unknown fault")
        if config.timestep_s <= 0 or config.duration_s <= config.timestep_s:
            raise ValueError("duration and timestep must be positive")

        t = np.arange(0, config.duration_s, config.timestep_s)
        bus = config.bus_voltage_v * (0.86 if config.fault == "low_bus" else 1.0)
        airflow = config.airflow_factor * (0.45 if config.fault == "fan_degraded" else 1.0)
        filtering = config.filter_quality * (0.45 if config.fault == "filter_degraded" else 1.0)
        current = self._duty_cycle(t, config.load_peak_a, config.profile)
        efficiency = self._efficiency(current, bus, config.switching_khz)
        p_out = bus * current
        p_loss = p_out * (1 / efficiency - 1)

        # First-order RC thermal response to instantaneous power loss.
        r_total = self.thermal_r_jc + self.thermal_r_ca_nom / max(airflow, 0.15)
        junction = np.empty_like(t)
        junction[0] = config.ambient_c
        for i in range(1, len(t)):
            steady = config.ambient_c + p_loss[i] * r_total
            junction[i] = junction[i - 1] + (steady - junction[i - 1]) * config.timestep_s / self.thermal_tau_s
        heatsink = config.ambient_c + p_loss * self.thermal_r_ca_nom / max(airflow, 0.15)

        # Approximate output ripple and conducted-emissions indicator.
        ripple_mv = (34 + 2.4 * current + 1400 / config.switching_khz) * (1 + 0.35 * (1 - filtering))
        emi_margin_dbuv = 14.0 - 0.085 * current - 0.025 * abs(config.switching_khz - 80) - 5.0 * (1 - filtering)
        derating = np.clip((junction - 105) / 20, 0, 1)
        state = np.where(junction >= self.junction_limit_c, "TRIP", np.where(derating > 0, "DERATE", "NOMINAL"))

        samples = pd.DataFrame({
            "time_s": t, "bus_v": bus, "load_a": current, "output_power_w": p_out,
            "loss_w": p_loss, "efficiency_pct": efficiency * 100, "junction_c": junction,
            "heatsink_c": heatsink, "ripple_mv_pp": ripple_mv,
            "emi_margin_dbuv": emi_margin_dbuv, "derating_fraction": derating, "state": state,
        })
        final = samples.iloc[-1]
        summary = {
            "peak_power_kw": samples.output_power_w.max() / 1000,
            "mean_efficiency_pct": samples.efficiency_pct.mean(),
            "peak_junction_c": samples.junction_c.max(),
            "minimum_emi_margin_dbuv": samples.emi_margin_dbuv.min(),
            "peak_ripple_mv_pp": samples.ripple_mv_pp.max(),
            "thermal_headroom_c": self.junction_limit_c - samples.junction_c.max(),
            "final_state": final.state,
        }
        return SimulationResult(samples=samples, summary=summary)
