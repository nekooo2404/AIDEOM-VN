"""M1 forecast module for AIDEOM-VN.

This standalone module exposes the Cobb-Douglas forecasting functions used by
exercise 12 while delegating the implementation to ``production.py``.
"""

from __future__ import annotations

import pandas as pd

from .production import estimate_tfp, fitted_output, forecast_2030, growth_decomposition, var_extension_forecast


def run_m1(macro: pd.DataFrame) -> dict[str, pd.DataFrame | float]:
    """Run TFP estimation, fitted GDP and 2030 forecast."""

    tfp = estimate_tfp(macro)
    fitted, mape = fitted_output(macro)
    forecast = forecast_2030(macro)
    var_forecast, var_metadata = var_extension_forecast(macro)
    decomposition = growth_decomposition(macro)
    return {
        "tfp": tfp,
        "fitted": fitted,
        "mape": float(mape),
        "forecast": forecast,
        "decomposition": decomposition,
        "var_forecast": var_forecast,
        "var_metadata": var_metadata,
    }
