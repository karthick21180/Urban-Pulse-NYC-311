

import os
import time
import pandas as pd
from pathlib import Path
from getpass import getpass
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import OperationalError, InterfaceError
from sqlalchemy.types import String

# 1. Read CSV files
path = Path(__file__).parent

df = pd.read_csv(path / "cleaned_311_data.csv",
                 dtype={"unique_key": "string", "incident_zip": "string"})

monthly = pd.read_csv(path / "monthly_counts.csv")

# 3. Convert date columns
dates = ["created_date", "closed_date", "due_date",
         "resolution_action_updated_date"]

for col in dates:
    df[col] = pd.to_datetime(df[col], format="ISO8601")

# 4. Connect to MySQL
password = os.getenv("MYSQL_PASSWORD") or getpass("Enter MySQL password: ")

url = URL.create("mysql+pymysql", username="root",
                 password=password, host="localhost",
                 port=3306, database="urban_pulse_db")

engine = create_engine(url)

# 5. Batch loading with retry
def load_table(data, table, dtype=None):
    for attempt in range(3):
        try:
            data.to_sql(table, engine, if_exists="replace",
                        index=False, chunksize=1000, dtype=dtype)
            return
        except (OperationalError, InterfaceError):
            if attempt == 2:
                raise
            time.sleep(5)

# 6. Load staging tables
try:
    load_table(df, "service_requests_staging", {
        "unique_key": String(50),
        "incident_zip": String(20),
        "complaint_type": String(255, collation="utf8mb4_bin")
    })

    load_table(monthly, "monthly_request_counts_staging")

    with engine.begin() as conn:

        # 7. Validate staging tables
        rows, ids = conn.execute(text(
            "SELECT COUNT(*), COUNT(DISTINCT unique_key) FROM service_requests_staging"
        )).one()

        count = conn.execute(text(
            "SELECT COUNT(*) FROM monthly_request_counts_staging"
        )).scalar()

        if rows != len(df) or ids != rows or count != len(monthly):
            raise ValueError("Validation failed.")

        conn.execute(text(
            "ALTER TABLE service_requests_staging ADD PRIMARY KEY (unique_key)"
        ))

        # 8. Publish tables (requires empty destination tables)
        conn.execute(text("""
            RENAME TABLE
            service_requests_staging TO service_requests,
            monthly_request_counts_staging TO monthly_request_counts
        """))

        print("Service requests loaded:", rows)
        print("Monthly records loaded:", count)
        print("Data loaded successfully.")

finally:
    engine.dispose()
