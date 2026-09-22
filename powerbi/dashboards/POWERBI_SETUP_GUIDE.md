# Power BI Setup & Implementation Guide

This guide details how to build the 5-page **E-Commerce Return Fraud Detection & Business Intelligence Dashboard** using Power BI Desktop and PostgreSQL/SQLite datasets.

---

## 1. Database Connection & Star Schema

### Data Sources
Connect Power BI to your database (PostgreSQL database or SQLite `data/processed/fraud_platform.db` via ODBC):

* `customers` (Dimension)
* `products` (Dimension)
* `orders` (Fact)
* `returns` (Fact)
* `fraud_cases` (Fact)
* `inventory` (Dimension)

### Data Relationships
* `orders[customer_id]` 1 ── * `customers[customer_id]`
* `returns[order_id]` * ── 1 `orders[order_id]`
* `returns[customer_id]` * ── 1 `customers[customer_id]`
* `returns[ordered_product_id]` * ── 1 `products[product_id]`
* `fraud_cases[return_id]` 1 ── 1 `returns[return_id]`

---

## 2. Power BI 5-Page Specification

### PAGE 1 — Executive Overview
* **KPI Cards**:
  * Total Orders
  * Total Returns
  * Return Rate (%)
  * Potentially Suspicious Returns
  * Suspicious Return Rate (%)
  * Potentially Suspicious Refund Exposure (₹)
  * Product Mismatch Rate (%)
* **Visuals**:
  * Line Chart: Monthly Return Trend vs. Suspicious Return Volume
  * Bar Chart: Category-wise Return Rate & Mismatch Volume
  * Filled Map / Table: Return Rate by Customer Region

### PAGE 2 — Customer Risk Analytics
* **Table / Matrix**: Customer ID, Name, Total Orders, Total Returns, Return Rate, Total Refund Amount, Product Mismatch Count, Risk Score, Risk Level.
* **Visuals**:
  * Donut Chart: Customer Risk Distribution (LOW vs MEDIUM vs HIGH)
  * Histogram: Return Rate Distribution across Customer Segments
  * High-Risk Roster: Filterable list of customers with Risk Score > 60.

### PAGE 3 — Return Investigation
* **Interactive Investigation Card**:
  * Select Return ID or Case ID via Slicer.
  * Side-by-side card showing Ordered Product Name & Price vs. Returned Product Name & Price.
  * Callout: Price Difference Gap (₹) & Price Difference Percentage (%).
  * Risk Score Gauge (0 to 100) & Risk Level Badge.
  * Explanatory Risk Reasons Text Box listing exact rules triggered.

### PAGE 4 — Product Analytics
* **Table**: Most Returned Products, Category, Brand, Total Returns, Mismatch Count, Total Refund Amount, Avg Refund Amount.
* **Visuals**:
  * Clustered Bar Chart: Top Returned Brands vs. Product Mismatch Rate.
  * Scatter Plot: Product Price vs. Return Rate.

### PAGE 5 — Operational Analytics
* **Visuals**:
  * Warehouse Inventory & Stock Levels vs. Returned Quantities.
  * Regional Processing Time & Warehouse Return Rate.
  * Refund Status Breakdown (Approved vs Pending vs Rejected).

---

## 3. Recommended Colors & Themes
* **Theme**: Dark Slate / Professional BI Navy
* **LOW Risk**: `#10b981` (Emerald Green)
* **MEDIUM Risk**: `#f59e0b` (Amber Yellow)
* **HIGH Risk**: `#f43f5e` (Rose Red)
* **Accent**: `#0284c7` (Sky Blue)
