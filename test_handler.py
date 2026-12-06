import pytest
from handler import execute_action, handle_webhook

DEFAULT_PAYLOAD = {
    "date_range": {"start": "2023-01-01", "end": "2023-12-31"},
    "channel_ids": ["stripe", "asaas", "blinq", "shopee"],
    "historical_revenue": 12_500_000,
    "anomaly_threshold_pct": 15,
    "include_confidence_interval": True
}
TENANT_CTX = {"tenant_id": "t1", "env": "test"}

def test_forecast_cashflow_default_payload():
    result = execute_action("forecast_cashflow", DEFAULT_PAYLOAD, TENANT_CTX)
    assert result["status"] == "success"
    forecast = result["forecast"]
    assert isinstance(forecast, list)
    assert len(forecast) == 12
    # Check first forecast value
    assert forecast[0]["date"].startswith("2023-01-01")
    assert abs(forecast[0]["forecast"] - 12_500_000) < 1e-6
    # Check 12th month forecast value (compounded 5% per month)
    from decimal import Decimal
    expected_11 = float(Decimal(12_500_000) * (Decimal(1.05) ** 11))
    assert abs(forecast[11]["forecast"] - expected_11) < 1e-2
    # All forecast values should be increasing
    for i in range(1, 12):
        assert forecast[i]["forecast"] > forecast[i-1]["forecast"]

def test_detect_anomaly_and_score_kpi_edge_cases():
    # Edge: negative revenue, high threshold, empty channels
    payload = {
        "date_range": {"start": "2022-06-01", "end": "2022-12-31"},
        "channel_ids": [],
        "historical_revenue": -5000,
        "anomaly_threshold_pct": 200,
        "include_confidence_interval": False
    }
    # detect_anomaly with no channels returns empty anomalies
    result = execute_action("detect_anomaly", payload, TENANT_CTX)
    assert result["status"] == "success"
    assert result["anomalies"] == []
    # score_executive_kpi with no channels returns empty kpi_scores
    result2 = execute_action("score_executive_kpi", payload, TENANT_CTX)
    assert result2["status"] == "success"
    assert result2["kpi_scores"] == {}
    # Now test with one channel, zero revenue, zero threshold
    payload2 = payload.copy()
    payload2["channel_ids"] = ["b2b"]
    payload2["historical_revenue"] = 0
    payload2["anomaly_threshold_pct"] = 0
    result3 = execute_action("detect_anomaly", payload2, TENANT_CTX)
    assert result3["status"] == "success"
    assert result3["anomalies"] == []

def test_handle_webhook_bigquery_data_event():
    # Simulate a webhook event for a BigQuery data anomaly
    payload = {
        "date_range": {"start": "2024-01-01", "end": "2024-01-31"},
        "channel_ids": ["bigquery"],
        "historical_revenue": 1_000_000,
        "anomaly_threshold_pct": 10,
        "include_confidence_interval": False
    }
    # Use an event_type that triggers detect_anomaly
    event_type = "invoice.payment_failed"
    result = handle_webhook(event_type, payload, TENANT_CTX)
    assert result["handled"] is True
    assert result["event_type"] == event_type
    assert "result" in result
    assert result["result"]["status"] == "success"
    assert isinstance(result["result"]["anomalies"], list)
    # Use an event_type that triggers forecast_cashflow
    event_type2 = "orders/paid"
    result2 = handle_webhook(event_type2, payload, TENANT_CTX)
    assert result2["handled"] is True
    assert result2["event_type"] == event_type2
    assert "forecast" in result2["result"]
    # Use an unknown event_type
    result3 = handle_webhook("random.event", payload, TENANT_CTX)
    assert result3["handled"] is False
    assert result3["event_type"] == "random.event"

def test_invalid_and_boundary_payloads():
    # Not a dict
    with pytest.raises(ValueError):
        execute_action("forecast_cashflow", "notadict", TENANT_CTX)
    # Missing required key
    bad_payload = DEFAULT_PAYLOAD.copy()
    del bad_payload["date_range"]
    with pytest.raises(ValueError):
        execute_action("forecast_cashflow", bad_payload, TENANT_CTX)
    # historical_revenue not a number
    bad_payload2 = DEFAULT_PAYLOAD.copy()
    bad_payload2["historical_revenue"] = "notanumber"
    with pytest.raises(ValueError):
        execute_action("forecast_cashflow", bad_payload2, TENANT_CTX)
    # anomaly_threshold_pct not a number
    bad_payload3 = DEFAULT_PAYLOAD.copy()
    bad_payload3["anomaly_threshold_pct"] = None
    with pytest.raises(ValueError):
        execute_action("forecast_cashflow", bad_payload3, TENANT_CTX)
    # Unknown action
    result = execute_action("unknown_action", DEFAULT_PAYLOAD, TENANT_CTX)
    assert result["status"] == "error"
    assert "Unknown action" in result["message"]
    # Zero-length channel_ids for score_executive_kpi
    payload = DEFAULT_PAYLOAD.copy()
    payload["channel_ids"] = []
    result2 = execute_action("score_executive_kpi", payload, TENANT_CTX)
    assert result2["status"] == "success"
    assert result2["kpi_scores"] == {}