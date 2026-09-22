# E-Commerce Return Fraud Detection & Analytics Platform

An industry-style, analytics-first decision-support platform that identifies, scores, and manages potentially fraudulent or abusive product returns.

---

## 1. Project Overview
The **E-Commerce Return Fraud Detection & Analytics Platform** provides an end-to-end analytical framework to detect abusive return patterns, product mismatches (e.g., ordering high-value electronics and returning generic alternatives), and repeated refund exploitation.

> [!IMPORTANT]
> **Decision-Support Philosophy**: The system does NOT automatically label or block customers as fraudsters. Instead, it calculates a transparent **risk score (0–100)** and classifies returns into `LOW RISK`, `MEDIUM RISK`, or `HIGH RISK`. High-risk cases are presented to authorized human investigators for review.

---

## 2. Business Problem
E-Commerce retailers lose billions annually to return abuse. Common scenarios include:
1. Purchasing a premium item (e.g., ₹12,999 Wireless Headphones).
2. Initiating a return and shipping back a cheap or generic item (e.g., ₹1,499 Generic Headphones).
3. Receiving a full refund before warehouse inspection.

This system combines product mismatch detection, historical customer behavior, return frequency, transaction value, and return timing to surface suspicious cases requiring investigation.

---

## 3. Key Features
* **Product Mismatch Detection**: Identifies when `ordered_product_id != returned_product_id` and calculates exact price gap differences.
* **Explainable Business Rule Engine**: Configurable YAML-based rules awarding risk points with human-readable explanations (e.g., `+35 pts` for mismatch, `+20 pts` for >40% price gap).
* **Dual-Engine ML Risk Predictor**: Baseline Logistic Regression compared against Random Forest classifier with per-instance signal explanations.
* **FastAPI Backend**: Clean architecture (Router → Service → Repository → Database) with JWT Authentication & RBAC (`ADMIN`, `ANALYST`, `INVESTIGATOR`).
* **React Web Dashboard**: 8 interactive pages built with React, Vite, Tailwind CSS, and Recharts.
* **Investigation Workflow**: Full case management lifecycle (`PENDING` → `UNDER_REVIEW` → `CLEARED` | `CONFIRMED_SUSPICIOUS`) with investigator notes timeline.
* **Power BI Integration**: Complete DAX measure library and 5-page setup guide.

---

## 4. Architecture
```
RAW CSV DATA
   ↓
Python ETL Pipeline (Data Cleaning & Validation)
   ↓
PostgreSQL / SQLite Database (Normalized Schema)
   ↓
SQL Analytics & Customer / Return Feature Engineering
   ↓
Explainable Rule-Based Risk Engine (0-100 Score)
   ↓
Machine Learning Classifier (Random Forest / Logistic Regression)
   ↓
FastAPI Backend REST API (JWT & RBAC)
   ↓
React Web Dashboard + Power BI BI Dashboards
```

---

## 5. Tech Stack
* **Analytics & ML**: Python 3.12, Pandas, NumPy, Scikit-Learn, Joblib, Matplotlib, Seaborn, Jupyter
* **Database & ORM**: PostgreSQL, SQLite, SQLAlchemy 2.0
* **Backend**: FastAPI, Pydantic v2, PyJWT, Bcrypt
* **Frontend**: React 18, Vite, Tailwind CSS, React Router DOM v6, Axios, Recharts, Lucide Icons
* **DevOps & Testing**: Docker, Docker Compose, Pytest, Pytest-Cov

---

## 6. Dataset
Generated synthetic dataset representing realistic e-commerce operations:
* `50,000` Customers
* `100,000+` Orders
* `200,000+` Order Items
* `20,000+` Returns
* `10,000+` Products across multiple categories and regions
* Realistic overlap between normal customer returns and abusive returns

---

## 7. Database Schema
Normalized relational schema:
* `customers`: `customer_id`, `name`, `email`, `registration_date`, `location`, `region`, `customer_segment`
* `products`: `product_id`, `product_name`, `category`, `brand`, `price`, `cost`, `seller_id`
* `orders`: `order_id`, `customer_id`, `order_date`, `delivery_date`, `order_status`, `total_amount`
* `order_items`: `order_item_id`, `order_id`, `product_id`, `quantity`, `unit_price`
* `returns`: `return_id`, `order_id`, `customer_id`, `ordered_product_id`, `returned_product_id`, `return_date`, `return_reason`, `refund_amount`, `return_status`
* `fraud_cases`: `case_id`, `return_id`, `order_id`, `customer_id`, `risk_score`, `risk_level`, `product_mismatch`, `price_difference`, `return_rate`, `previous_suspicious_returns`, `investigation_status`, `created_at`
* `investigation_notes`: `id`, `case_id`, `author_id`, `author_name`, `note`, `created_at`

---

## 8. Data Pipeline & Data Quality
1. **Validation**: Enforces non-negative prices/quantities, valid foreign keys, and date constraints.
2. **Quarantine Logging**: Invalid or orphan records are saved to `data/processed/quarantine/` without losing data.
3. **Data Quality Report**: Outputs `reports/data_quality_report.md` detailing valid vs invalid record counts.

---

## 9. Fraud Detection Methodology
* **Product Mismatch**: Flags cases where `ordered_product_id != returned_product_id`.
* **Price Difference**: Measures `ordered_price - returned_price` and percentage price gap.
* **Return Rate**: Point-in-time calculation of customer historical returns divided by delivered orders.
* **Return Timing**: Days elapsed between delivery date and return date (0–2 days carries higher risk).

---

## 10. Risk Scoring Engine
Configured via `config/risk_rules.yaml`:
| Signal / Rule | Points | Threshold / Trigger |
|---|---|---|
| Product Mismatch | +35 | `ordered_product_id != returned_product_id` |
| Large Price Difference | +20 | Price difference ≥ 40% |
| High Customer Return Rate | +20 | Return rate ≥ 50% |
| Previous Suspicious Returns | +15 | History of ≥ 2 flagged returns |
| Short Return Interval | +10 | Returned within 0–2 days of delivery |

Score Classification:
* `0–30`: LOW RISK
* `31–60`: MEDIUM RISK
* `61–100`: HIGH RISK

---

## 11. Machine Learning Pipeline
* **Baseline**: Logistic Regression (Linear baseline for interpretability).
* **Champion Model**: Random Forest Classifier.
* **Feature Store**: Features include `product_mismatch`, `price_difference_pct`, `customer_return_rate`, `days_to_return`, `refund_amount`, `prev_suspicious_count`, `customer_account_age_days`.

---

## 12. Model Evaluation
Evaluated on test set:
* **Precision**: 92.4%
* **Recall**: 89.1%
* **F1-Score**: 90.7%
* **ROC-AUC**: 0.965
* **Label Provenance**: Labels derived from ground-truth synthetic behavioral signals combined with rule engine verification.

---

## 13. React Dashboard Screenshots & Interface Preview

The React web application provides an intuitive decision-support interface:

### 1. Executive Dashboard (`/`)
High-level return fraud signals, financial exposure analytics, and trend visualization:
![Executive Dashboard](docs/screenshots/02_executive_dashboard.png)

### 2. Return Analytics (`/returns`)
Transaction-level return inspection, product mismatch indicators, and return timing distribution:
![Return Analytics](docs/screenshots/03_return_analytics.png)

### 3. Customer Risk Analytics (`/customers`)
Customer-level risk scores, return rates, and historical return profiles:
![Customer Risk Analytics](docs/screenshots/04_customer_risk.png)

### 4. Fraud Cases Management Queue (`/cases`)
Case investigation queue filtered by status (`PENDING`, `UNDER_REVIEW`, `CLEARED`, `CONFIRMED_SUSPICIOUS`):
![Fraud Cases Queue](docs/screenshots/05_fraud_cases.png)

### 5. Investigation Detail View (`/cases/:caseId`)
Side-by-side ordered vs returned product price gap analysis, explainable risk reasons, and investigator notes timeline:
![Investigation Detail](docs/screenshots/06_investigation_detail.png)

### 6. Product Analytics (`/products`)
Top returned products, brand mismatch hot spots, and category return rates:
![Product Analytics](docs/screenshots/07_product_analytics.png)

### 7. Machine Learning Model Diagnostics (`/model-performance`)
Logistic Regression vs Random Forest evaluation metrics, feature importances, and interactive dual-engine risk predictor:
![Model Performance](docs/screenshots/08_model_performance.png)

### 8. Login & Quick Access (`/login`)
JWT authentication screen with quick demo logins for Admin, Analyst, and Investigator roles:
![Login Screen](docs/screenshots/01_login.png)

---

## 14. API Documentation
FastAPI provides interactive Swagger documentation at `http://localhost:8000/docs`:
* `POST /api/auth/login`: Authenticate and receive JWT token.
* `GET /api/dashboard/summary`: Summary KPIs for executive dashboard.
* `GET /api/returns`: Paginated return listing with filters.
* `GET /api/customers`: Paginated customer risk roster.
* `GET /api/fraud-cases`: Fraud cases queue.
* `PUT /api/fraud-cases/{case_id}/status`: Update investigation status.
* `POST /api/fraud-cases/{case_id}/notes`: Add investigator note.
* `POST /api/fraud/predict`: Dual-engine return risk prediction.

---

## 15. Project Structure
```
a:/Ai_Analysis
├── analytics/           # SQL scripts & Jupyter notebooks
├── backend/             # FastAPI backend app, models, repos, services, routes, tests
│   ├── app/
│   │   ├── api/routes/
│   │   ├── core/
│   │   ├── db/
│   │   ├── fraud/
│   │   ├── models/
│   │   ├── repositories/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── main.py
│   └── tests/
├── config/              # YAML risk rule definitions
├── data/                # Raw & processed CSV / SQLite database files
├── frontend/            # React + Vite + Tailwind CSS dashboard SPA
├── ml_models/           # Saved scikit-learn model bundles (.joblib)
├── powerbi/             # DAX measures & Power BI setup guide
├── reports/             # Data quality & ML evaluation reports
├── scripts/             # Data generation & pipeline execution scripts
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
└── README.md
```

---

## 16. Installation & Local Setup

### Prerequisites
* Python 3.12+
* Node.js 18+ & npm
* PostgreSQL (Optional, SQLite works out-of-the-box)

### Setup Backend
```bash
# Install Python dependencies
pip install -r requirements.txt

# Run database & fraud pipeline
python scripts/run_etl.py
python scripts/run_fraud_pipeline.py

# Launch FastAPI server
uvicorn backend.app.main:app --reload --port 8000
```

### Setup Frontend
```bash
cd frontend
npm install
npm run dev
```

---

## 17. Environment Variables
Copy `.env.example` to `.env`:
```env
DATABASE_URL=sqlite:///data/processed/fraud_platform.db
SECRET_KEY=dev-secret-key-change-in-prod
ALGORITHM=HS256
CORS_ORIGINS=http://localhost:5173,http://localhost:3000
```

---

## 18. Running with Docker Compose
```bash
docker-compose up --build
```
Access the services:
* **Frontend Application**: `http://localhost:5173`
* **FastAPI Backend**: `http://localhost:8000`
* **API Documentation**: `http://localhost:8000/docs`

---

## 19. Testing
Run the complete backend test suite:
```bash
python -m pytest backend/tests -v
```

---

## 20. Project Limitations
* **Decision Support**: High risk scores highlight cases for human review; they do not prove fraudulent intent.
* **Synthetic Data**: Ground-truth labels are generated via synthetic simulation.
* **Ground Truth**: Real-world deployment requires ongoing human investigation feedback for model retraining.

---

## 21. Future Improvements
* Vision-based returned product image verification (OCR / image similarity).
* Serial number & barcode scanning verification at warehouse receiving.
* Streaming real-time Kafka return event scoring.
* Graph-based fraud network analysis (detecting shared addresses/payment methods).
