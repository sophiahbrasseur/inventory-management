from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime, timedelta
from typing import List, Optional
from pydantic import BaseModel
from mock_data import inventory_items, orders, demand_forecasts, backlog_items, spending_summary, monthly_spending, category_spending, recent_transactions, purchase_orders

app = FastAPI(title="Factory Inventory Management System")

# Quarter mapping for date filtering
QUARTER_MAP = {
    'Q1-2025': ['2025-01', '2025-02', '2025-03'],
    'Q2-2025': ['2025-04', '2025-05', '2025-06'],
    'Q3-2025': ['2025-07', '2025-08', '2025-09'],
    'Q4-2025': ['2025-10', '2025-11', '2025-12']
}

def filter_by_month(items: list, month: Optional[str]) -> list:
    """Filter items by month/quarter based on order_date field"""
    if not month or month == 'all':
        return items

    if month.startswith('Q'):
        # Handle quarters
        if month in QUARTER_MAP:
            months = QUARTER_MAP[month]
            return [item for item in items if any(m in item.get('order_date', '') for m in months)]
    else:
        # Direct month match
        return [item for item in items if month in item.get('order_date', '')]

    return items

def apply_filters(items: list, warehouse: Optional[str] = None, category: Optional[str] = None,
                 status: Optional[str] = None) -> list:
    """Apply common filters to a list of items"""
    filtered = items

    if warehouse and warehouse != 'all':
        filtered = [item for item in filtered if item.get('warehouse') == warehouse]

    if category and category != 'all':
        filtered = [item for item in filtered if item.get('category', '').lower() == category.lower()]

    if status and status != 'all':
        filtered = [item for item in filtered if item.get('status', '').lower() == status.lower()]

    return filtered

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Data models
class InventoryItem(BaseModel):
    id: str
    sku: str
    name: str
    category: str
    warehouse: str
    quantity_on_hand: int
    reorder_point: int
    unit_cost: float
    location: str
    last_updated: str

class Order(BaseModel):
    id: str
    order_number: str
    customer: str
    items: List[dict]
    status: str
    order_date: str
    expected_delivery: str
    total_value: float
    actual_delivery: Optional[str] = None
    warehouse: Optional[str] = None
    category: Optional[str] = None

class DemandForecast(BaseModel):
    id: str
    item_sku: str
    item_name: str
    current_demand: int
    forecasted_demand: int
    trend: str
    period: str
    unit_cost: Optional[float] = None
    quantity_on_hand: Optional[int] = None

class BacklogItem(BaseModel):
    id: str
    order_id: str
    item_sku: str
    item_name: str
    quantity_needed: int
    quantity_available: int
    days_delayed: int
    priority: str
    has_purchase_order: Optional[bool] = False

class PurchaseOrder(BaseModel):
    id: str
    backlog_item_id: str
    supplier_name: str
    quantity: int
    unit_cost: float
    expected_delivery_date: str
    status: str
    created_date: str
    notes: Optional[str] = None

class CreatePurchaseOrderRequest(BaseModel):
    backlog_item_id: str
    supplier_name: str
    quantity: int
    unit_cost: float
    expected_delivery_date: str
    notes: Optional[str] = None

# API endpoints
@app.get("/")
def root():
    return {"message": "Factory Inventory Management System API", "version": "1.0.0"}

@app.get("/api/inventory", response_model=List[InventoryItem])
def get_inventory(
    warehouse: Optional[str] = None,
    category: Optional[str] = None
):
    """Get all inventory items with optional filtering"""
    return apply_filters(inventory_items, warehouse, category)

@app.get("/api/inventory/{item_id}", response_model=InventoryItem)
def get_inventory_item(item_id: str):
    """Get a specific inventory item"""
    item = next((item for item in inventory_items if item["id"] == item_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    return item

@app.get("/api/orders", response_model=List[Order])
def get_orders(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get all orders with optional filtering"""
    filtered_orders = apply_filters(orders, warehouse, category, status)
    filtered_orders = filter_by_month(filtered_orders, month)
    return filtered_orders

@app.get("/api/orders/{order_id}", response_model=Order)
def get_order(order_id: str):
    """Get a specific order"""
    order = next((order for order in orders if order["id"] == order_id), None)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order

@app.get("/api/demand", response_model=List[DemandForecast])
def get_demand_forecasts():
    """Get demand forecasts"""
    return demand_forecasts

@app.get("/api/backlog", response_model=List[BacklogItem])
def get_backlog():
    """Get backlog items with purchase order status"""
    # Add has_purchase_order flag to each backlog item
    result = []
    for item in backlog_items:
        item_dict = dict(item)
        # Check if this backlog item has a purchase order
        has_po = any(po["backlog_item_id"] == item["id"] for po in purchase_orders)
        item_dict["has_purchase_order"] = has_po
        result.append(item_dict)
    return result

@app.get("/api/dashboard/summary")
def get_dashboard_summary(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get summary statistics for dashboard with optional filtering"""
    # Filter inventory
    filtered_inventory = apply_filters(inventory_items, warehouse, category)

    # Filter orders
    filtered_orders = apply_filters(orders, warehouse, category, status)
    filtered_orders = filter_by_month(filtered_orders, month)

    total_inventory_value = sum(item["quantity_on_hand"] * item["unit_cost"] for item in filtered_inventory)
    low_stock_items = len([item for item in filtered_inventory if item["quantity_on_hand"] <= item["reorder_point"]])
    pending_orders = len([order for order in filtered_orders if order["status"] in ["Processing", "Backordered"]])
    total_backlog_items = len(backlog_items)

    return {
        "total_inventory_value": round(total_inventory_value, 2),
        "low_stock_items": low_stock_items,
        "pending_orders": pending_orders,
        "total_backlog_items": total_backlog_items,
        "total_orders_value": sum(order["total_value"] for order in filtered_orders)
    }

@app.get("/api/spending/summary")
def get_spending_summary():
    """Get spending summary statistics"""
    return spending_summary

@app.get("/api/spending/monthly")
def get_monthly_spending():
    """Get monthly spending breakdown"""
    return monthly_spending

@app.get("/api/spending/categories")
def get_category_spending():
    """Get spending by category"""
    return category_spending

@app.get("/api/spending/transactions")
def get_recent_transactions():
    """Get recent transactions"""
    return recent_transactions

@app.get("/api/reports/quarterly")
def get_quarterly_reports():
    """Get quarterly performance reports"""
    # Calculate quarterly statistics from orders
    quarters = {}

    for order in orders:
        order_date = order.get('order_date', '')
        # Determine quarter
        if '2025-01' in order_date or '2025-02' in order_date or '2025-03' in order_date:
            quarter = 'Q1-2025'
        elif '2025-04' in order_date or '2025-05' in order_date or '2025-06' in order_date:
            quarter = 'Q2-2025'
        elif '2025-07' in order_date or '2025-08' in order_date or '2025-09' in order_date:
            quarter = 'Q3-2025'
        elif '2025-10' in order_date or '2025-11' in order_date or '2025-12' in order_date:
            quarter = 'Q4-2025'
        else:
            continue

        if quarter not in quarters:
            quarters[quarter] = {
                'quarter': quarter,
                'total_orders': 0,
                'total_revenue': 0,
                'delivered_orders': 0,
                'avg_order_value': 0
            }

        quarters[quarter]['total_orders'] += 1
        quarters[quarter]['total_revenue'] += order.get('total_value', 0)
        if order.get('status') == 'Delivered':
            quarters[quarter]['delivered_orders'] += 1

    # Calculate averages and fulfillment rate
    result = []
    for q, data in quarters.items():
        if data['total_orders'] > 0:
            data['avg_order_value'] = round(data['total_revenue'] / data['total_orders'], 2)
            data['fulfillment_rate'] = round((data['delivered_orders'] / data['total_orders']) * 100, 1)
        result.append(data)

    # Sort by quarter
    result.sort(key=lambda x: x['quarter'])
    return result

@app.get("/api/reports/monthly-trends")
def get_monthly_trends():
    """Get month-over-month trends"""
    months = {}

    for order in orders:
        order_date = order.get('order_date', '')
        if not order_date:
            continue

        # Extract month (format: YYYY-MM-DD)
        month = order_date[:7]  # Gets YYYY-MM

        if month not in months:
            months[month] = {
                'month': month,
                'order_count': 0,
                'revenue': 0,
                'delivered_count': 0
            }

        months[month]['order_count'] += 1
        months[month]['revenue'] += order.get('total_value', 0)
        if order.get('status') == 'Delivered':
            months[month]['delivered_count'] += 1

    # Convert to list and sort
    result = list(months.values())
    result.sort(key=lambda x: x['month'])
    return result

# ---------------------------------------------------------------------------
# Restocking
# ---------------------------------------------------------------------------
RESTOCK_LEAD_TIME_DAYS = 14  # fixed lead time for every restocking order

# Submitted restocking orders live in memory only (reset on restart, like all other data)
restocking_orders: list = []

class RestockItem(BaseModel):
    sku: str
    name: str
    quantity: int
    unit_cost: float
    total_cost: float
    shortfall: int  # units needed to cover forecast; quantity < shortfall means partially funded
    trend: str

class RestockRecommendation(BaseModel):
    budget: float
    total_cost: float
    remaining_budget: float
    items: List[RestockItem]

class RestockOrderLine(BaseModel):
    sku: str
    quantity: int

class CreateRestockOrderRequest(BaseModel):
    budget: float
    items: List[RestockOrderLine]

class RestockOrder(BaseModel):
    id: str
    order_number: str
    budget: float
    items: List[RestockItem]
    total_value: float
    status: str
    submitted_at: str
    expected_delivery: str
    lead_time_days: int

def build_restock_candidates() -> list:
    """Forecast items that need stock, ranked by demand growth then trend.

    Shortfall = forecasted demand minus what's already on hand. Items already
    covered (shortfall <= 0) or without a unit cost are not candidates.
    Ranking: biggest forecast increase (forecasted - current) first; ties go to
    'increasing' trends, then 'stable', then 'decreasing'.
    """
    trend_rank = {"increasing": 0, "stable": 1, "decreasing": 2}
    candidates = []
    for f in demand_forecasts:
        unit_cost = f.get("unit_cost")
        if not unit_cost:
            continue
        shortfall = f["forecasted_demand"] - f.get("quantity_on_hand", 0)
        if shortfall <= 0:
            continue
        candidates.append({**f, "shortfall": shortfall,
                           "growth": f["forecasted_demand"] - f["current_demand"]})
    candidates.sort(key=lambda c: (-c["growth"], trend_rank.get(c["trend"], 3)))
    return candidates

def to_restock_item(candidate: dict, quantity: int) -> dict:
    return {
        "sku": candidate["item_sku"],
        "name": candidate["item_name"],
        "quantity": quantity,
        "unit_cost": candidate["unit_cost"],
        "total_cost": round(quantity * candidate["unit_cost"], 2),
        "shortfall": candidate["shortfall"],
        "trend": candidate["trend"],
    }

@app.get("/api/restocking/recommendations", response_model=RestockRecommendation)
def get_restock_recommendations(budget: float):
    """Recommend forecast items to restock within a budget.

    Greedy fill in ranked order: an item is fully funded if it fits; the first
    item that doesn't fit gets as many units as the remaining budget allows,
    then filling stops so higher-ranked items always take priority.
    """
    if budget < 0:
        raise HTTPException(status_code=400, detail="Budget must not be negative")

    remaining = budget
    items = []
    for c in build_restock_candidates():
        full_cost = c["shortfall"] * c["unit_cost"]
        if full_cost <= remaining:
            quantity = c["shortfall"]
        else:
            quantity = int(remaining // c["unit_cost"])
        if quantity <= 0:
            break
        item = to_restock_item(c, quantity)
        items.append(item)
        remaining -= item["total_cost"]
        if quantity < c["shortfall"]:
            break

    total = round(sum(i["total_cost"] for i in items), 2)
    return {"budget": budget, "total_cost": total,
            "remaining_budget": round(budget - total, 2), "items": items}

@app.post("/api/restocking-orders", response_model=RestockOrder, status_code=201)
def create_restock_order(request: CreateRestockOrderRequest):
    """Submit a restocking order.

    Prices and names come from the server's forecast data, never from the
    client, so the total can't be tampered with. The total must fit the budget.
    """
    if not request.items:
        raise HTTPException(status_code=400, detail="Order must contain at least one item")

    by_sku = {f["item_sku"]: f for f in demand_forecasts if f.get("unit_cost")}
    lines = []
    seen = set()
    for line in request.items:
        forecast = by_sku.get(line.sku)
        if forecast is None:
            raise HTTPException(status_code=400, detail=f"Unknown SKU: {line.sku}")
        if line.sku in seen:
            raise HTTPException(status_code=400, detail=f"Duplicate SKU: {line.sku}")
        if line.quantity <= 0:
            raise HTTPException(status_code=400, detail=f"Quantity must be positive for {line.sku}")
        seen.add(line.sku)
        shortfall = forecast["forecasted_demand"] - forecast.get("quantity_on_hand", 0)
        lines.append(to_restock_item({**forecast, "shortfall": max(shortfall, 0)}, line.quantity))

    total = round(sum(i["total_cost"] for i in lines), 2)
    if total > request.budget:
        raise HTTPException(status_code=400, detail="Order total exceeds budget")

    now = datetime.now()
    number = len(restocking_orders) + 1
    order = {
        "id": f"RST-{number}",
        "order_number": f"RST-{now.year}-{number:04d}",
        "budget": request.budget,
        "items": lines,
        "total_value": total,
        "status": "Submitted",
        "submitted_at": now.isoformat(timespec="seconds"),
        "expected_delivery": (now + timedelta(days=RESTOCK_LEAD_TIME_DAYS)).isoformat(timespec="seconds"),
        "lead_time_days": RESTOCK_LEAD_TIME_DAYS,
    }
    restocking_orders.append(order)
    return order

@app.get("/api/restocking-orders", response_model=List[RestockOrder])
def get_restock_orders():
    """Get submitted restocking orders, newest first"""
    return list(reversed(restocking_orders))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
