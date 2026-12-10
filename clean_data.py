import pandas as pd
from pathlib import Path

# 1. Read raw data
path = Path(__file__).parent
df = pd.read_csv(path / "raw_311_data.csv", dtype="string")

print("Raw data shape:", df.shape)
print(df.head())
print(df.dtypes)
print(df.isna().sum())

# 2. Clean text columns
for col in df.columns:
    df[col] = df[col].str.strip().replace("", pd.NA)

# 3. Check missing and duplicate IDs
print("Missing IDs:", df["unique_key"].isna().sum())
print("Duplicate IDs:", df["unique_key"].duplicated().sum())

# 4. Convert date columns
date_columns = [
    "created_date", "closed_date",
    "due_date", "resolution_action_updated_date"
]

for col in date_columns:
    original = df[col].copy()
    df[col] = pd.to_datetime(df[col], format="ISO8601", errors="coerce")
    df[col + "_parse_error"] = original.notna() & df[col].isna()
    print(col, "parse errors:", df[col + "_parse_error"].sum())

# 5. Calculate resolution hours
df["invalid_date_order"] = df["closed_date"] < df["created_date"]

duration = df["closed_date"] - df["created_date"]

df["resolution_hours"] = duration.dt.total_seconds() / 3600

df.loc[df["invalid_date_order"], "resolution_hours"] = pd.NA

df["is_closed"] = df["closed_date"].notna()

# 6. Create time-based columns
df["created_year"] = df["created_date"].dt.year
df["created_month"] = df["created_date"].dt.strftime("%Y-%m")
df["created_weekday"] = df["created_date"].dt.day_name()
df["created_hour"] = df["created_date"].dt.hour

# 7. Clean latitude and longitude
for col in ["latitude", "longitude"]:
    original = df[col].copy()
    df[col] = pd.to_numeric(df[col], errors="coerce")
    df[col + "_parse_error"] = original.notna() & df[col].isna()
    print(col, "parse errors:", df[col + "_parse_error"].sum())

df["usable_coordinates"] = (
    df["latitude"].between(-90, 90) &
    df["longitude"].between(-180, 180)
).fillna(False)

# 8. Final validation
print("Invalid dates:", df["invalid_date_order"].sum())
print("Valid durations:", df["resolution_hours"].count())
print("Usable coordinates:", df["usable_coordinates"].sum())
print("Earliest date:", df["created_date"].min())
print("Latest date:", df["created_date"].max())
print(df["created_month"].value_counts().sort_index())
print("Cleaned data shape:", df.shape)

# 9. Save cleaned data
df.to_csv(path / "cleaned_311_data.csv", index=False)

print("Data cleaning completed successfully.")
