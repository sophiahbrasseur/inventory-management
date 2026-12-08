"""
Tests for the restocking endpoints: budget-based recommendations and order submission.
"""
import pytest

import main


@pytest.fixture(autouse=True)
def clear_restocking_orders():
    """Submitted orders are stored in memory; isolate each test."""
    main.restocking_orders.clear()
    yield
    main.restocking_orders.clear()


class TestRecommendations:
    def test_zero_budget_recommends_nothing(self, client):
        data = client.get("/api/restocking/recommendations?budget=0").json()
        assert data["items"] == []
        assert data["total_cost"] == 0
        assert data["remaining_budget"] == 0

    def test_negative_budget_rejected(self, client):
        assert client.get("/api/restocking/recommendations?budget=-1").status_code == 400

    def test_missing_budget_rejected(self, client):
        assert client.get("/api/restocking/recommendations").status_code == 422

    def test_never_exceeds_budget(self, client):
        for budget in (1000, 25000, 100000, 250000, 500000):
            data = client.get(f"/api/restocking/recommendations?budget={budget}").json()
            assert data["total_cost"] <= budget
            assert data["remaining_budget"] == pytest.approx(budget - data["total_cost"])

    def test_large_budget_funds_every_shortfall(self, client):
        data = client.get("/api/restocking/recommendations?budget=10000000").json()
        assert data["items"]
        for item in data["items"]:
            assert item["quantity"] == item["shortfall"]

    def test_excludes_items_already_covered_by_stock(self, client):
        # PSU-501 (on hand 420 > forecast 252) and MTR-304 (decreasing) need no restock
        skus = {i["sku"] for i in client.get("/api/restocking/recommendations?budget=10000000").json()["items"]}
        assert "PSU-501" not in skus
        assert "MTR-304" not in skus

    def test_ranked_by_demand_growth(self, client):
        items = client.get("/api/restocking/recommendations?budget=10000000").json()["items"]
        forecasts = {f["item_sku"]: f for f in main.demand_forecasts}
        growth = [forecasts[i["sku"]]["forecasted_demand"] - forecasts[i["sku"]]["current_demand"] for i in items]
        assert growth == sorted(growth, reverse=True)

    def test_partial_funding_stops_filling(self, client):
        # Budget big enough for the top item plus only part of the next one
        top = client.get("/api/restocking/recommendations?budget=10000000").json()["items"]
        budget = top[0]["total_cost"] + top[1]["unit_cost"] * 3
        data = client.get(f"/api/restocking/recommendations?budget={budget}").json()
        assert len(data["items"]) == 2
        assert data["items"][0]["quantity"] == data["items"][0]["shortfall"]
        assert data["items"][1]["quantity"] == 3
        assert data["items"][1]["quantity"] < data["items"][1]["shortfall"]


class TestPlaceOrder:
    def test_order_is_created_with_lead_time(self, client):
        response = client.post("/api/restocking-orders", json={
            "budget": 50000, "items": [{"sku": "GSK-203", "quantity": 100}]})
        assert response.status_code == 201
        order = response.json()
        assert order["status"] == "Submitted"
        assert order["lead_time_days"] == main.RESTOCK_LEAD_TIME_DAYS
        assert order["total_value"] == pytest.approx(100 * 64.0)
        assert order["order_number"].startswith("RST-")

    def test_price_comes_from_server_not_client(self, client):
        response = client.post("/api/restocking-orders", json={
            "budget": 50000, "items": [{"sku": "GSK-203", "quantity": 10, "unit_cost": 0.01}]})
        assert response.json()["items"][0]["unit_cost"] == 64.0

    def test_submitted_orders_are_listed_newest_first(self, client):
        for qty in (1, 2):
            client.post("/api/restocking-orders", json={
                "budget": 50000, "items": [{"sku": "GSK-203", "quantity": qty}]})
        orders = client.get("/api/restocking-orders").json()
        assert [o["items"][0]["quantity"] for o in orders] == [2, 1]

    @pytest.mark.parametrize("payload", [
        {"budget": 50000, "items": []},
        {"budget": 50000, "items": [{"sku": "NOPE-000", "quantity": 1}]},
        {"budget": 50000, "items": [{"sku": "GSK-203", "quantity": 0}]},
        {"budget": 50000, "items": [{"sku": "GSK-203", "quantity": -5}]},
        {"budget": 50000, "items": [{"sku": "GSK-203", "quantity": 1}, {"sku": "GSK-203", "quantity": 1}]},
        {"budget": 100, "items": [{"sku": "GSK-203", "quantity": 100}]},
    ])
    def test_invalid_orders_rejected(self, client, payload):
        assert client.post("/api/restocking-orders", json=payload).status_code == 400
        assert client.get("/api/restocking-orders").json() == []
