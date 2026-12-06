import json
import re
from datetime import datetime, timedelta
from decimal import Decimal
import statistics
import hashlib
import hmac
from urllib.parse import urlparse, parse_qs

def execute_action(action: str, payload: dict, tenant_ctx: dict) -> dict:
    validate_payload(payload)
    
    if action == "forecast_cashflow":
        return forecast_cashflow(payload)
    elif action == "detect_anomaly":
        return detect_anomaly(payload)
    elif action == "score_executive_kpi":
        return score_executive_kpi(payload)
    else:
        return {"status": "error", "message": "Unknown action"}

def validate_payload(payload: dict) -> None:
    if not isinstance(payload, dict):
        raise ValueError("Payload must be a dictionary.")
    
    required_keys = ["date_range", "channel_ids", "historical_revenue", "anomaly_threshold_pct", "include_confidence_interval"]
    for key in required_keys:
        if key not in payload:
            raise ValueError(f"Missing required key: {key}")
    
    if not isinstance(payload["historical_revenue"], (int, float)):
        raise ValueError("historical_revenue must be a number.")
    if not isinstance(payload["anomaly_threshold_pct"], (int, float)):
        raise ValueError("anomaly_threshold_pct must be a number.")

def forecast_cashflow(payload: dict) -> dict:
    start_date = datetime.fromisoformat(payload["date_range"]["start"])
    end_date = datetime.fromisoformat(payload["date_range"]["end"])
    historical_revenue = Decimal(payload["historical_revenue"])
    
    forecast = []
    for month in range(12):
        forecast_date = start_date + timedelta(days=30 * month)
        forecast_value = historical_revenue * (1 + Decimal(0.05)) ** month
        forecast.append({"date": forecast_date.isoformat(), "forecast": float(forecast_value)})
    
    return {"status": "success", "forecast": forecast}

def detect_anomaly(payload: dict) -> dict:
    historical_revenue = Decimal(payload["historical_revenue"])
    threshold_pct = Decimal(payload["anomaly_threshold_pct"]) / 100
    expected_revenue = historical_revenue * (1 + threshold_pct)
    
    anomalies = []
    for channel_id in payload["channel_ids"]:
        # Simulate revenue data for each channel
        channel_revenue = historical_revenue * Decimal(0.8)  # Example calculation
        if channel_revenue > expected_revenue:
            anomalies.append({"channel_id": channel_id, "revenue": float(channel_revenue)})
    
    return {"status": "success", "anomalies": anomalies}

def score_executive_kpi(payload: dict) -> dict:
    kpi_scores = {}
    for channel_id in payload["channel_ids"]:
        kpi_scores[channel_id] = {"score": 0.0}  # Placeholder for actual scoring logic
    
    return {"status": "success", "kpi_scores": kpi_scores}

def handle_webhook(event_type: str, payload: dict, tenant_ctx: dict) -> dict:
    if event_type in ["invoice.payment_failed", "PAYMENT_OVERDUE"]:
        action = "detect_anomaly"
    elif event_type in ["orders/paid", "order.created"]:
        action = "forecast_cashflow"
    else:
        return {"handled": False, "event_type": event_type}
    
    result = execute_action(action, payload, tenant_ctx)
    return {"handled": True, "event_type": event_type, "result": result}

def hmac_verify(data: str, secret: str, signature: str) -> bool:
    computed_signature = hmac.new(secret.encode(), data.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(computed_signature, signature)

def parse_webhook_url(url: str) -> dict:
    parsed_url = urlparse(url)
    return parse_qs(parsed_url.query)

def calculate_compound_interest(principal: Decimal, rate: Decimal, time: int) -> Decimal:
    return principal * ((1 + rate) ** time)

def calculate_statistics(data: list) -> dict:
    return {
        "mean": float(statistics.mean(data)),
        "median": float(statistics.median(data)),
        "stdev": float(statistics.stdev(data)) if len(data) > 1 else 0.0
    }