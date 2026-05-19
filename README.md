# SME Segmentor

SME Segmentor is a final-year computer science project built with FastHTML, Faststrap, Pandas, Scikit-learn, Plotly, and SQLAlchemy. It helps transaction-based SMEs upload customer sales data, segment customers with RFM + K-Means clustering, evaluate clustering quality, predict new customer segments, export results, and generate PDF reports.

The current version is a multiuser web application. Each user can create an account, sign in, run their own segmentations, and only access their own saved runs.

![Dashboard Screenshot](screenshots/dashboard_page.png)

## Table Of Contents

- Overview
- Key Features
- Tech Stack
- Folder Structure
- What Kind Of SME Data This Supports
- Screenshots
- Requirements
- Installation And Setup
- Running The App
- User Workflow
- Environment Variables
- Database Behaviour
- PDF Reports And Exports
- Debugging Guide
- Cleanup And Reset Behaviour
- Known Limits
- Release Notes For This Repository

## Overview

This project is designed for SMEs that keep customer-linked transaction history and want to answer questions like:

- Who are our highest-value customers?
- Which customers are loyal, promising, at-risk, or inactive?
- How many useful customer groups exist in our business?
- What action should we take for each customer segment?
- If a new customer has these RFM values, which segment do they belong to?

The system takes uploaded CSV transaction data, cleans it, computes RFM features, evaluates multiple cluster counts, trains a K-Means model, stores the run, and presents the results in business-friendly pages.

## Key Features

### 1. Multiuser Authentication

- User registration
- Login and logout
- Session-based access control
- Each user only sees their own runs, exports, reports, and prediction models

### 2. CSV Upload And Column Mapping

- Upload transaction CSV files through the browser
- Drag-and-drop upload zone
- Loading feedback during upload
- CSV preview before segmentation
- Manual mapping for:
  - customer ID
  - transaction date
  - transaction amount
- Derived amount option when the dataset has `Quantity` and `UnitPrice`

### 3. Data Cleaning And RFM Engineering

- Handles `utf-8` and `latin-1`
- Drops unusable rows
- Parses transaction dates
- Cleans numeric transaction amounts
- Removes zero and negative transaction values
- Removes duplicate transaction records
- Computes:
  - Recency
  - Frequency
  - Monetary
- Applies scaling and transformation before clustering

### 4. K-Means Segmentation Engine

- Evaluates cluster counts from `K=2` to `K=10`
- Stores:
  - WCSS
  - silhouette score
  - Davies-Bouldin index
- Selects the final K automatically
- Trains a reusable clustering pipeline
- Saves model artifacts for later prediction
- Maps technical clusters to business-friendly archetypes

### 5. Dashboard And Saved Run History

- Summary KPI cards
- PCA scatter plot
- Customers-per-segment chart
- Segment share chart
- Per-user saved run history from the upload page
- Resume older runs without uploading a new dataset

### 6. Segment Profiles

- Segment cards with average RFM values
- Customer count and percentage share
- Recommended business actions per segment
- Customer-level drill-down page
- CSV export for all segments or a single segment

### 7. Cluster Evaluation Page

- Elbow chart
- Silhouette chart
- Full metrics table
- Displays the chosen K for the active run

### 8. Prediction Page

- Predicts the segment of a new or hypothetical customer
- Uses the saved model from a selected run
- Displays:
  - predicted segment
  - meaning of the segment
  - recommended action
  - reference average RFM for that segment

### 9. PDF Report Generation

- Download a run summary as PDF
- Includes:
  - run summary
  - cluster metrics snapshot
  - segment profile table
- Available per saved run

### 10. Reset / Fresh Start

- Reset only your own workspace
- Removes your saved runs, assignments, transactions, and model files
- Does not remove other users' work

## Tech Stack

- Python
- FastHTML
- Faststrap
- Pandas
- NumPy
- Scikit-learn
- Plotly
- SQLAlchemy
- python-dotenv
- python-multipart
- ReportLab
- SQLite or PostgreSQL

## Folder Structure

```text
sme_segmentation/
├── app/
│   ├── domain/
│   │   ├── models/
│   │   └── services/
│   ├── infrastructure/
│   │   └── database/
│   └── presentation/
│       ├── assets/
│       │   └── models/
│       ├── components/
│       └── routes/
├── screenshots/
├── .env.example
├── .gitignore
├── main.py
├── README.md
└── requirements.txt
```

## What Kind Of SME Data This Supports

This project is meant for transaction-based SME datasets, not arbitrary spreadsheets.

### Good Fit

- retail sales exports
- POS exports
- ecommerce transaction history
- pharmacy sales logs
- supermarket customer purchases
- hospitality or restaurant repeat-customer sales logs
- service businesses with repeated paid visits and customer IDs

### Minimum Data Needed

Your file must allow the system to derive:

- a customer identifier
- a transaction date
- a transaction amount

The amount can come from either:

- one direct amount column such as `Amount`, `Sales`, `Total`, `TransactionAmount`
- or `Quantity` plus `UnitPrice`

### Not A Good Fit

- payroll files
- inventory-only records
- CRM contact lists without transaction values
- catalog spreadsheets
- website analytics without customer purchase value

## Screenshots

Current screenshots included in the repository:

- `screenshots/upload_page.png`
- `screenshots/upload_page_loaded.png`
- `screenshots/dashboard_page.png`
- `screenshots/segments_page.png`
- `screenshots/evaluate_page.png`
- `screenshots/predict_page.png`

Screenshots that would still improve the GitHub presentation if you want a fuller portfolio-style README:

- `login_page.png`
- `register_page.png`
- `saved_runs_history.png`
- `segment_detail_page.png`
- a screenshot of the generated PDF report preview page or downloaded report excerpt

The project is still usable without these, but they would make the repository feel more complete visually.

## Requirements

Before running the project, make sure you have:

- Python 3.11 or newer installed
- `pip` available
- Git installed if you want to clone/push the repository

If you do not already have Python:

1. Go to the official Python download page: `https://www.python.org/downloads/`
2. Download a current Python 3 release for Windows, macOS, or Linux
3. During installation on Windows, enable `Add Python to PATH`
4. Confirm installation:

```powershell
python --version
pip --version
```

## Installation And Setup

### 1. Clone The Repository

```powershell
git clone https://github.com/Evayoung/SME-Summarizer.git
cd SME-Summarizer
```

### 2. Create A Virtual Environment

Windows PowerShell:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

macOS / Linux:

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies

```powershell
pip install -r requirements.txt
```

### 4. Create Your Environment File

Copy `.env.example` into `.env` and adjust it if needed.

Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

macOS / Linux:

```bash
cp .env.example .env
```

### 5. Review Database Choice

The easiest local setup uses SQLite:

```env
DATABASE_URL=sqlite:///./sme_segmentation.db
MODELS_DIR=app/presentation/assets/models
SESSION_SECRET=replace-with-a-long-random-secret
```

If you prefer PostgreSQL:

```env
DATABASE_URL=postgresql://postgres:password@localhost:5432/sme_segmentation
MODELS_DIR=app/presentation/assets/models
SESSION_SECRET=replace-with-a-long-random-secret
```

## Running The App

Start the server with:

```powershell
python main.py
```

The app runs at:

```text
http://localhost:5017
```

Important setup note:

- You do not need to manually create the SQLite database file first.
- The application auto-creates the database tables on startup.
- The local database file is intentionally not tracked in Git.

## User Workflow

### First-Time Use

1. Open the app in your browser
2. Create an account
3. Sign in
4. Upload a CSV dataset
5. Map the required columns
6. Run segmentation
7. Review results across the dashboard, segments, evaluate, and predict pages

### Returning Later

1. Sign in again
2. Open the upload page
3. Use the saved run history section to reopen previous analyses

## Environment Variables

The application supports the following environment variables:

```env
DATABASE_URL=sqlite:///./sme_segmentation.db
MODELS_DIR=app/presentation/assets/models
SESSION_SECRET=replace-with-a-long-random-secret
```

### Variable Meanings

- `DATABASE_URL`
  - database connection string
  - supports SQLite or PostgreSQL
- `MODELS_DIR`
  - folder where trained `joblib` model artifacts are written
- `SESSION_SECRET`
  - secret key for session cookies
  - use a strong random value in real deployments

## Database Behaviour

The app persists:

- users
- customers
- transactions
- segmentation runs
- segment assignments

Notes:

- tables are auto-created on startup
- user data is isolated by account
- old local DB files can be deleted safely if you want a fresh installation
- if you remove the SQLite file, the app recreates the schema on next run

## PDF Reports And Exports

### CSV Export

- export all segment assignments for a run
- export one segment only

### PDF Export

- download a formal PDF summary for a run
- useful for supervisor review, submission appendix, or business presentation

## Debugging Guide

### The App Does Not Start

Check:

- Python is installed correctly
- the virtual environment is activated
- dependencies were installed
- `.env` exists and is valid

Useful checks:

```powershell
python --version
pip show python-fasthtml
pip show faststrap
pip show sqlalchemy
```

### Database Errors

If PostgreSQL fails:

- confirm the database exists
- confirm the username and password
- confirm the host and port

Quick fallback:

```env
DATABASE_URL=sqlite:///./sme_segmentation.db
```

### Upload Works But Segmentation Fails

Check that:

- the file has a customer column
- the date column is parseable
- the amount column is numeric or derivable
- there are at least 10 unique customers

### Prediction Fails

Prediction depends on a saved model artifact from a completed run.

If prediction fails:

- rerun segmentation
- confirm `MODELS_DIR` is writable
- confirm you did not reset your workspace after training

### PDF Report Issues

If PDF generation fails:

- confirm `reportlab` installed correctly
- make sure the run still exists for the logged-in user

### Blank Or Empty Pages

Check:

- whether the current user has any runs yet
- whether the workspace was reset
- whether you are signed in to the correct account

## Cleanup And Reset Behaviour

### What Is Ignored In Git

This repository is configured to ignore:

- `venv/`
- `.env`
- `.sesskey`
- SQLite database files
- generated `joblib` models
- Python cache files

### Reset Button

The in-app reset button:

- clears only the signed-in user's records
- removes the user's trained model files
- keeps other users' data safe

## Known Limits

- best suited to transaction-based SME datasets
- batch segmentation, not streaming analytics
- cluster naming is heuristic and business-oriented
- performance depends on file size and local machine resources
- very old runs created before the multiuser model was added may need to be recreated under a user account

## Release Notes For This Repository

This GitHub-ready version is intentionally cleaned for source control:

- local virtual environment excluded
- local `.env` excluded
- session secret file excluded
- database file excluded
- generated model artifacts excluded
- caches excluded

That means someone cloning the repository will need to:

1. create a new virtual environment
2. install dependencies
3. create `.env`
4. run `python main.py`

After that, the app should initialize its own database automatically and be ready for use.
