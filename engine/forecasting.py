import numpy as np

from engine.expression_parser import ExpressionValidationError


def forecast(values, horizon=5, method="linear"):
    values = np.asarray(values, dtype=float)
    if values.ndim != 1 or len(values) < 3:
        raise ExpressionValidationError("Forecasting requires at least three numeric observations")
    if not np.isfinite(values).all():
        raise ExpressionValidationError("Forecast values must be finite")
    horizon = int(horizon)
    if horizon < 1 or horizon > 100:
        raise ExpressionValidationError("Forecast horizon must be between 1 and 100")
    x = np.arange(len(values), dtype=float)
    if method == "linear":
        degree = 1
        method_name = "Ordinary least-squares linear trend"
    elif method == "quadratic":
        degree = 2
        method_name = "Ordinary least-squares quadratic trend"
    else:
        raise ExpressionValidationError("Forecast method must be linear or quadratic")
    coefficients = np.polyfit(x, values, degree)
    fitted = np.polyval(coefficients, x)
    residuals = values - fitted
    future_x = np.arange(len(values), len(values) + horizon, dtype=float)
    predictions = np.polyval(coefficients, future_x)
    rmse = float(np.sqrt(np.mean(residuals**2)))
    mae = float(np.mean(np.abs(residuals)))
    total_variance = float(np.sum((values - values.mean())**2))
    r_squared = 1 - float(np.sum(residuals**2) / total_variance) if total_variance else 1.0
    interval = 1.96 * rmse
    return {
        "method": method_name,
        "observations": values.tolist(),
        "fitted": fitted.tolist(),
        "residuals": residuals.tolist(),
        "forecast": predictions.tolist(),
        "lower_95": (predictions - interval).tolist(),
        "upper_95": (predictions + interval).tolist(),
        "metrics": {"rmse": rmse, "mae": mae, "r_squared": r_squared},
        "assumptions": "Historical patterns are assumed to continue; intervals are approximate and do not model structural change.",
    }

