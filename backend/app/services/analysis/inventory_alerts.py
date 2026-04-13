"""Inventory / Stock Alerts analysis module."""

from datetime import date

import pandas as pd

from app.services.analysis.base import (
    AlertItem,
    AnalysisModule,
    AnalysisResult,
    SummaryTable,
    register_module,
)


@register_module("inventory_alerts")
class InventoryAlertsModule(AnalysisModule):
    module_name = "inventory_alerts"
    required_fields = ["product_name", "current_stock"]
    optional_fields = ["sku_code", "min_stock_level", "unit_cost", "category"]

    def analyze(
        self,
        df: pd.DataFrame,
        report_date: date,
        comparison_data: dict[str, pd.DataFrame] | None = None,
    ) -> AnalysisResult:
        df = self._parse_currency(df, ["unit_cost"])
        df["current_stock"] = pd.to_numeric(df.get("current_stock", pd.Series()), errors="coerce").fillna(0)
        if "min_stock_level" in df.columns:
            df["min_stock_level"] = pd.to_numeric(df["min_stock_level"], errors="coerce").fillna(0)

        metrics = self._compute_metrics(df)
        tables = self._build_tables(df)
        alerts = self._check_alerts(df, metrics)

        # Use sales data for velocity-based analysis if available
        sales_df = comparison_data.get("sales_30d") if comparison_data else None
        if sales_df is not None and len(sales_df) > 0:
            velocity_table, velocity_alerts = self._velocity_analysis(df, sales_df)
            tables.extend(velocity_table)
            alerts.extend(velocity_alerts)

        return AnalysisResult(
            module_name=self.module_name,
            metrics=metrics,
            trends=[],
            alerts=alerts,
            tables=tables,
            metadata={"report_date": report_date.isoformat(), "total_products": len(df)},
        )

    def _compute_metrics(self, df: pd.DataFrame) -> dict:
        global_threshold = self.thresholds.get("low_stock_threshold", 10)

        zero_stock = df[df["current_stock"] == 0]
        if "min_stock_level" in df.columns:
            low_stock = df[
                (df["current_stock"] > 0)
                & (df["current_stock"] < df["min_stock_level"])
            ]
        else:
            low_stock = df[
                (df["current_stock"] > 0)
                & (df["current_stock"] < global_threshold)
            ]

        healthy_stock = df[~df.index.isin(zero_stock.index) & ~df.index.isin(low_stock.index)]

        stock_value = 0.0
        if "unit_cost" in df.columns:
            stock_value = (df["current_stock"] * df["unit_cost"]).sum()

        return {
            "total_products": len(df),
            "zero_stock_count": len(zero_stock),
            "low_stock_count": len(low_stock),
            "healthy_stock_count": len(healthy_stock),
            "total_stock_value": round(stock_value, 2),
            "total_units_in_stock": int(df["current_stock"].sum()),
        }

    def _check_alerts(self, df: pd.DataFrame, metrics: dict) -> list[AlertItem]:
        alerts = []

        # Zero stock alert
        zero_stock = df[df["current_stock"] == 0]
        if len(zero_stock) > 0:
            product_list = zero_stock["product_name"].head(10).tolist()
            alerts.append(AlertItem(
                alert_type="zero_stock",
                severity="critical",
                title=f"{len(zero_stock)} products at ZERO stock",
                description=f"Products with no stock: {', '.join(product_list)}{'...' if len(zero_stock) > 10 else ''}",
                data={"products": product_list, "count": len(zero_stock)},
            ))

        # Low stock alert
        global_threshold = self.thresholds.get("low_stock_threshold", 10)
        if "min_stock_level" in df.columns:
            low_stock = df[(df["current_stock"] > 0) & (df["current_stock"] < df["min_stock_level"])]
        else:
            low_stock = df[(df["current_stock"] > 0) & (df["current_stock"] < global_threshold)]

        if len(low_stock) > 0:
            product_list = low_stock["product_name"].head(10).tolist()
            alerts.append(AlertItem(
                alert_type="low_stock",
                severity="warning",
                title=f"{len(low_stock)} products below minimum stock level",
                description=f"Low stock products: {', '.join(product_list)}",
                data={"products": product_list, "count": len(low_stock)},
            ))

        return alerts

    def _build_tables(self, df: pd.DataFrame) -> list[SummaryTable]:
        tables = []

        # Zero stock products
        zero_stock = df[df["current_stock"] == 0]
        if len(zero_stock) > 0:
            cols_to_show = ["product_name"]
            if "sku_code" in df.columns:
                cols_to_show.append("sku_code")
            if "category" in df.columns:
                cols_to_show.append("category")
            cols_to_show.append("current_stock")

            tables.append(SummaryTable(
                title="Out of Stock Products",
                columns=cols_to_show,
                rows=zero_stock[cols_to_show].to_dict(orient="records"),
            ))

        # Low stock products
        global_threshold = self.thresholds.get("low_stock_threshold", 10)
        if "min_stock_level" in df.columns:
            low = df[(df["current_stock"] > 0) & (df["current_stock"] < df["min_stock_level"])]
        else:
            low = df[(df["current_stock"] > 0) & (df["current_stock"] < global_threshold)]

        if len(low) > 0:
            cols_to_show = ["product_name", "current_stock"]
            if "min_stock_level" in df.columns:
                cols_to_show.append("min_stock_level")
            tables.append(SummaryTable(
                title="Low Stock Products",
                columns=cols_to_show,
                rows=low[cols_to_show].sort_values("current_stock").to_dict(orient="records"),
            ))

        # Stock value by category
        if "category" in df.columns and "unit_cost" in df.columns:
            df_with_value = df.copy()
            df_with_value["stock_value"] = df_with_value["current_stock"] * df_with_value["unit_cost"]
            by_cat = (
                df_with_value.groupby("category")
                .agg(
                    total_units=("current_stock", "sum"),
                    total_value=("stock_value", "sum"),
                    products=("product_name", "count"),
                )
                .sort_values("total_value", ascending=False)
                .reset_index()
            )
            tables.append(SummaryTable(
                title="Stock Value by Category",
                columns=["category", "total_units", "total_value", "products"],
                rows=by_cat.to_dict(orient="records"),
            ))

        return tables

    def _velocity_analysis(
        self, inventory_df: pd.DataFrame, sales_df: pd.DataFrame
    ) -> tuple[list[SummaryTable], list[AlertItem]]:
        """Estimate days of supply based on 30-day sales velocity."""
        tables = []
        alerts = []

        sales_df = self._parse_currency(sales_df, ["total_amount"])
        if "quantity" in sales_df.columns:
            sales_df["quantity"] = pd.to_numeric(sales_df["quantity"], errors="coerce").fillna(0)
        if "product_name" not in sales_df.columns:
            return tables, alerts

        # Daily sales velocity per product
        velocity = sales_df.groupby("product_name")["quantity"].sum() / 30
        velocity = velocity[velocity > 0]

        if len(velocity) == 0:
            return tables, alerts

        reorder = []
        days_threshold = self.thresholds.get("days_of_supply_alert", 7)
        for _, row in inventory_df.iterrows():
            product = row["product_name"]
            stock = row["current_stock"]
            if product in velocity.index and velocity[product] > 0:
                days_supply = stock / velocity[product]
                reorder.append({
                    "product_name": product,
                    "current_stock": int(stock),
                    "daily_velocity": round(velocity[product], 1),
                    "days_of_supply": round(days_supply, 1),
                })

        if reorder:
            reorder_df = pd.DataFrame(reorder).sort_values("days_of_supply")
            tables.append(SummaryTable(
                title="Reorder Suggestions (by Days of Supply)",
                columns=["product_name", "current_stock", "daily_velocity", "days_of_supply"],
                rows=reorder_df.head(10).to_dict(orient="records"),
            ))

            # Alert for items running out soon
            running_out = reorder_df[reorder_df["days_of_supply"] < days_threshold]
            if len(running_out) > 0:
                alerts.append(AlertItem(
                    alert_type="running_out",
                    severity="warning",
                    title=f"{len(running_out)} products will run out within {days_threshold} days",
                    description=f"At current sales velocity, these products need restocking: {', '.join(running_out['product_name'].head(5).tolist())}",
                    data={"products": running_out["product_name"].tolist()},
                ))

        return tables, alerts
