# MCA411-2 Regular Lab Exercise 10

## Sleep Health & Lifestyle Analytics

**Student:** Navin Jomi K  
**Register No:** 2647239  
**Class:** 2 MCA B

This Streamlit dashboard demonstrates DB-API connectivity and CRUD operations
for sleep-health records using SQLite or MySQL. The CSV dataset is used to
initialize an empty database or reset it with the first 15 records.

## Project files

- `2647239_P10_app.py` — Streamlit dashboard with Dashboard, Create, Read,
  Update, and Delete views.
- `db_operations.py` — parameterized SQLite and MySQL database operations.
- `sleep_health_lifestyle_dataset.csv` — source data for seeding.
- `sleep_health.db` — SQLite database file, created beside the application.

## Setup

From PowerShell, change to this directory and create an environment:

```powershell
cd "C:\Users\Dell\Desktop\Main\Python-Programming\Lab-10"
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

SQLite is ready to use after installing the requirements. The app creates the
`sleep_records` table if needed and seeds the first 15 CSV rows when that table
is empty. Use **Reset / Seed from CSV** in the sidebar to replace its data with
those sample rows.

## MySQL with XAMPP

1. Open the XAMPP Control Panel and start **MySQL**. If you also use phpMyAdmin,
   start **Apache**.
2. Configure the local MySQL `root` account to use password `root123`, as
   expected by this exercise. If you use another password, update
   `MYSQL_PASSWORD` in `db_operations.py`.
3. The app creates the `sleep_health_db` database and `sleep_records` table when
   they do not exist. MySQL is configured for `localhost`, user `root`.
4. Choose **MySQL** in the app sidebar. The sidebar reports connection status
   and displays the connection error if the server is unavailable.

The `quality_of_sleep` column is stored as a real-valued number so fractional
values in the source dataset (for example `4.9`) are preserved.

## Run

With the virtual environment active and the XAMPP MySQL service started if
needed:

```powershell
streamlit run 2647239_P10_app.py
```

Select a database, then use the sidebar navigation to explore the dashboard
and perform Create, Read, Update, and Delete operations. The Reset / Seed
button replaces the selected database's records with the first 15 rows from
the CSV file.
