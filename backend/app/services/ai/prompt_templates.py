"""Jinja2 prompt templates for converting analysis results into Claude prompts."""

from jinja2 import Environment, BaseLoader

from app.services.analysis.base import AnalysisResult

_env = Environment(loader=BaseLoader(), autoescape=False)


def render_module_prompt(module_result: AnalysisResult) -> str:
    """Render an analysis module's result into a prompt section for Claude."""
    renderer = MODULE_RENDERERS.get(module_result.module_name, _render_generic)
    return renderer(module_result)


def _render_sales_summary(r: AnalysisResult) -> str:
    m = r.metrics
    lines = [
        "=== SALES SUMMARY ===",
        f"Today's Revenue: {m.get('today_revenue', 0):,.2f}",
        f"Today's Orders: {m.get('today_orders', 0)}",
        f"Average Order Value: {m.get('today_avg_order_value', 0):,.2f}",
        f"Week-to-Date Revenue: {m.get('wtd_revenue', 0):,.2f}",
        f"Month-to-Date Revenue: {m.get('mtd_revenue', 0):,.2f}",
        f"Year-to-Date Revenue: {m.get('ytd_revenue', 0):,.2f}",
        f"Units Sold Today: {m.get('today_quantity_sold', 0)}",
    ]
    if "today_total_discount" in m:
        lines.append(f"Total Discounts Today: {m['today_total_discount']:,.2f}")
    if "today_total_tax" in m:
        lines.append(f"Total Tax Collected Today: {m['today_total_tax']:,.2f}")
    if "largest_sale" in m:
        ls = m["largest_sale"]
        lines.append(f"Largest Sale: {ls.get('amount', 0):,.2f} - {ls.get('product', 'N/A')} to {ls.get('customer', 'N/A')}")

    # Trends
    for t in r.trends:
        lines.append(f"Trend: {t.description}")

    # Tables
    for table in r.tables:
        lines.append(f"\n{table.title}:")
        for row in table.rows[:10]:
            parts = [f"{k}: {v}" for k, v in row.items()]
            lines.append(f"  - {', '.join(parts)}")

    # Alerts
    for a in r.alerts:
        lines.append(f"ALERT [{a.severity.upper()}]: {a.title} - {a.description}")

    return "\n".join(lines)


def _render_orders_fulfillment(r: AnalysisResult) -> str:
    m = r.metrics
    lines = [
        "=== ORDERS & FULFILLMENT ===",
        f"New Orders Today: {m.get('new_orders_today', 0)} (value: {m.get('new_orders_value', 0):,.2f})",
        f"Pending Orders (all time): {m.get('pending_orders_total', 0)} (value: {m.get('pending_orders_value', 0):,.2f})",
        f"Shipped Today: {m.get('shipped_today', 0)}",
        f"Delivered Today: {m.get('delivered_today', 0)}",
        f"Cancelled Today: {m.get('cancelled_today', 0)} (value: {m.get('cancellation_value', 0):,.2f})",
        f"Fulfillment Rate: {m.get('fulfillment_rate_pct', 0):.1f}%",
    ]
    _append_tables_and_alerts(lines, r)
    return "\n".join(lines)


def _render_inventory_alerts(r: AnalysisResult) -> str:
    m = r.metrics
    lines = [
        "=== INVENTORY / STOCK ALERTS ===",
        f"Total Products: {m.get('total_products', 0)}",
        f"Zero Stock (OUT OF STOCK): {m.get('zero_stock_count', 0)}",
        f"Low Stock: {m.get('low_stock_count', 0)}",
        f"Healthy Stock: {m.get('healthy_stock_count', 0)}",
        f"Total Stock Value: {m.get('total_stock_value', 0):,.2f}",
        f"Total Units in Stock: {m.get('total_units_in_stock', 0)}",
    ]
    _append_tables_and_alerts(lines, r)
    return "\n".join(lines)


def _render_payments_receivables(r: AnalysisResult) -> str:
    m = r.metrics
    lines = [
        "=== PAYMENTS & RECEIVABLES ===",
        f"Payments Received Today: {m.get('payments_received_today', 0):,.2f} ({m.get('payments_count_today', 0)} payments)",
        f"Total Outstanding Receivables: {m.get('total_outstanding', 0):,.2f}",
        "Aging Breakdown:",
        f"  0-30 days: {m.get('aging_0_30', 0):,.2f}",
        f"  31-60 days: {m.get('aging_31_60', 0):,.2f}",
        f"  61-90 days: {m.get('aging_61_90', 0):,.2f}",
        f"  90+ days: {m.get('aging_90_plus', 0):,.2f}",
        f"Upcoming Due (7 days): {m.get('upcoming_due_7days', 0):,.2f} ({m.get('upcoming_due_count', 0)} invoices)",
        f"Collection Rate: {m.get('collection_rate_pct', 0):.1f}%",
    ]
    _append_tables_and_alerts(lines, r)
    return "\n".join(lines)


def _render_expenses_payables(r: AnalysisResult) -> str:
    m = r.metrics
    lines = [
        "=== EXPENSES & PAYABLES ===",
        f"Today's Expenses: {m.get('today_expenses', 0):,.2f} ({m.get('today_transactions', 0)} transactions)",
        f"Month-to-Date Expenses: {m.get('mtd_expenses', 0):,.2f}",
        f"Monthly Average (3-month): {m.get('monthly_average', 0):,.2f}",
    ]
    _append_tables_and_alerts(lines, r)
    return "\n".join(lines)


def _render_cash_flow(r: AnalysisResult) -> str:
    m = r.metrics
    lines = [
        "=== CASH FLOW SNAPSHOT ===",
        f"Today: Inflow {m.get('today_inflow', 0):,.2f} | Outflow {m.get('today_outflow', 0):,.2f} | Net {m.get('today_net_cash_flow', 0):,.2f}",
        f"This Week: Inflow {m.get('week_inflow', 0):,.2f} | Outflow {m.get('week_outflow', 0):,.2f} | Net {m.get('week_net_cash_flow', 0):,.2f}",
    ]
    if "projected_7d" in m:
        lines.append(f"Projected Cash (7 days): {m['projected_7d']:,.2f}")
    if "projected_14d" in m:
        lines.append(f"Projected Cash (14 days): {m['projected_14d']:,.2f}")
    if "projected_30d" in m:
        lines.append(f"Projected Cash (30 days): {m['projected_30d']:,.2f}")
    if "avg_daily_outflow" in m:
        lines.append(f"Average Daily Outflow: {m['avg_daily_outflow']:,.2f}")
    _append_tables_and_alerts(lines, r)
    return "\n".join(lines)


def _render_tax_compliance(r: AnalysisResult) -> str:
    m = r.metrics
    regime = r.metadata.get("regime", "unknown")
    lines = [f"=== TAX & COMPLIANCE ({regime.upper()}) ==="]

    if regime == "india_gst":
        lines.append(f"MTD GST Collected: {m.get('mtd_gst_collected', 0):,.2f}")
        lines.append(f"MTD Taxable Sales: {m.get('mtd_taxable_sales', 0):,.2f}")
    elif regime == "us_quarterly":
        lines.append(f"MTD Sales Tax Collected: {m.get('mtd_sales_tax_collected', 0):,.2f}")
        lines.append(f"MTD Taxable Sales: {m.get('mtd_taxable_sales', 0):,.2f}")

    _append_tables_and_alerts(lines, r)
    return "\n".join(lines)


def _render_custom_kpis(r: AnalysisResult) -> str:
    m = r.metrics
    lines = ["=== CUSTOM KPIs ==="]
    kpis = m.get("kpis", [])
    for kpi in kpis:
        value = kpi.get("value", "N/A")
        lines.append(f"  {kpi.get('name', 'Unnamed')}: {value}")
    _append_tables_and_alerts(lines, r)
    return "\n".join(lines)


def _render_generic(r: AnalysisResult) -> str:
    lines = [f"=== {r.module_name.upper()} ==="]
    for k, v in r.metrics.items():
        lines.append(f"{k}: {v}")
    _append_tables_and_alerts(lines, r)
    return "\n".join(lines)


def _append_tables_and_alerts(lines: list[str], r: AnalysisResult):
    for table in r.tables:
        lines.append(f"\n{table.title}:")
        for row in table.rows[:10]:
            parts = [f"{k}: {v}" for k, v in row.items()]
            lines.append(f"  - {', '.join(parts)}")
    for a in r.alerts:
        lines.append(f"ALERT [{a.severity.upper()}]: {a.title} - {a.description}")


MODULE_RENDERERS = {
    "sales_summary": _render_sales_summary,
    "orders_fulfillment": _render_orders_fulfillment,
    "inventory_alerts": _render_inventory_alerts,
    "payments_receivables": _render_payments_receivables,
    "expenses_payables": _render_expenses_payables,
    "cash_flow": _render_cash_flow,
    "tax_compliance": _render_tax_compliance,
    "custom_kpis": _render_custom_kpis,
}
