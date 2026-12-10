
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

# Load cleaned data
path = Path(__file__).parent

df = pd.read_csv(
    path / "cleaned_311_data.csv",
    dtype={"unique_key": "string", "incident_zip": "string"}
)

print("Dataset shape:", df.shape)

# Select valid resolution durations
df["resolution_hours"] = pd.to_numeric(
    df["resolution_hours"], errors="coerce"
)
df.loc[df["resolution_hours"] < 0, "resolution_hours"] = None
resolution = df["resolution_hours"].dropna()

if resolution.empty:
    raise ValueError("No valid resolution durations.")

# Reusable function to print and save results
def save_result(data, name):
    print("\n", name)
    print(data)
    data.to_csv(path / (name + ".csv"))

# Reusable function to save charts
def save_chart(name):
    plt.tight_layout()
    plt.savefig(path / (name + ".png"), dpi=150)
    plt.close()

# 1. Total distinct requests
print("Total requests:", df["unique_key"].nunique())

# 2. Top 10 complaint types
complaints = df["complaint_type"].value_counts().head(10)
save_result(complaints, "top_10_complaints")
complaints.sort_values().plot(kind="barh", title="Top 10 Complaints")
save_chart("top_10_complaints")

# 3. Agency workload
agency = df["agency"].value_counts(dropna=False)
save_result(agency, "agency_workload")
agency.sort_values().plot(kind="barh", figsize=(10, 7), title="Agency Workload")
save_chart("agency_workload")

# 4. Borough request volume
borough = df["borough"].value_counts(dropna=False)
save_result(borough, "borough_request_volume")
borough.plot(kind="bar", title="Requests by Borough")
save_chart("borough_request_volume")

# 5. Monthly trend - full API counts
monthly = pd.read_csv(path / "monthly_counts.csv")
monthly["month"] = pd.to_datetime(monthly["month"])
monthly = monthly.sort_values("month")
print(monthly)
plt.plot(monthly["month"].dt.strftime("%Y-%m"), monthly["request_count"], marker="o")
plt.title("Monthly Request Trend - Full API Counts")
plt.xticks(rotation=45)
save_chart("monthly_request_trend")

# 6. Weekday and hourly demand
days = ["Monday", "Tuesday", "Wednesday", "Thursday",
        "Friday", "Saturday", "Sunday"]

demand = pd.crosstab(df["created_weekday"], df["created_hour"])
demand = demand.reindex(index=days, columns=range(24), fill_value=0)
save_result(demand, "weekday_hour_counts")

plt.figure(figsize=(12, 5))
plt.imshow(demand, aspect="auto", cmap="Blues")
plt.xticks(range(24))
plt.yticks(range(7), days)
plt.xlabel("Hour")
plt.colorbar(label="Requests")
plt.title("Weekday and Hourly Demand")
save_chart("weekday_hour_heatmap")

# 7. Request status distribution
status = df["status"].value_counts(dropna=False)
save_result(status, "request_status_counts")
status.plot(kind="bar", title="Request Status Distribution")
save_chart("request_status_distribution")

# 8. Descriptive statistics
stats = resolution.describe()
stats["range"] = resolution.max() - resolution.min()
stats["variance"] = resolution.var()
stats["mode"] = resolution.mode().iloc[0]
stats["skewness"] = resolution.skew()

q1 = resolution.quantile(0.25)
q3 = resolution.quantile(0.75)
iqr = q3 - q1
stats["IQR"] = iqr
save_result(stats, "resolution_statistics")

# 9. Median resolution by complaint type
category = df.groupby("complaint_type")["resolution_hours"].agg(
    valid_duration_count="count", median_hours="median"
).sort_values("median_hours", ascending=False)

save_result(category, "resolution_by_complaint_type")
chart = category[category["valid_duration_count"] >= 30].head(10)
if not chart.empty:
    chart["median_hours"].sort_values().plot(kind="barh", title="Median Hours by Complaint")
    save_chart("resolution_by_complaint_type")

# 10. Median resolution by agency
agency_time = df.groupby("agency")["resolution_hours"].agg(
    valid_duration_count="count", median_hours="median"
).sort_values("median_hours", ascending=False)

save_result(agency_time, "resolution_by_agency")
chart = agency_time[agency_time["valid_duration_count"] >= 30]
if not chart.empty:
    chart["median_hours"].sort_values().plot(kind="barh", title="Median Hours by Agency")
    save_chart("resolution_by_agency")

# 11. IQR outlier detection
lower = q1 - 1.5 * iqr
upper = q3 + 1.5 * iqr

df["resolution_outlier"] = (
    (df["resolution_hours"] < lower) |
    (df["resolution_hours"] > upper)
)

outliers = df[df["resolution_outlier"]]
print("Lower boundary:", lower)
print("Upper boundary:", upper)
print("Total outliers:", len(outliers))

outliers.to_csv(path / "resolution_outliers.csv", index=False)
longest = outliers.nlargest(10, "resolution_hours")
longest.to_csv(path / "longest_flagged_cases.csv", index=False)
print(longest[["unique_key", "complaint_type", "resolution_hours"]])

# 12. Skewness and distribution
print("Skewness:", resolution.skew())

plt.hist(resolution, bins=50, edgecolor="black")
plt.yscale("log")
plt.xlabel("Resolution hours")
plt.ylabel("Requests")
plt.title("Resolution Time Distribution")
save_chart("resolution_histogram")

plt.boxplot(resolution, vert=False)
plt.xlabel("Resolution hours")
plt.title("Resolution Time Boxplot")
save_chart("resolution_boxplot")

# 13. Geographic concentration
geo = borough.rename("request_count").to_frame()
geo["sample_percentage"] = (borough / len(df) * 100).round(2)
save_result(geo, "geographic_borough_summary")

# 14. Recorded closure rate by borough
df["is_closed"] = df["closed_date"].notna()

closure = df.groupby("borough", dropna=False)["is_closed"].agg(
    total_requests="size", recorded_closed="sum"
)
closure["closure_rate_percent"] = (
    closure["recorded_closed"] / closure["total_requests"] * 100
)
save_result(closure, "closure_rate_by_borough")

closure["closure_rate_percent"].plot(kind="bar", title="Closure Rate by Borough")
plt.ylim(0, 100)
save_chart("closure_rate_by_borough")

# 15. High volume and long resolution categories
priority = df.groupby("complaint_type").agg(
    request_count=("unique_key", "nunique"),
    valid_duration_count=("resolution_hours", "count"),
    median_hours=("resolution_hours", "median")
)

eligible = priority[priority["valid_duration_count"] >= 30]

volume_limit = eligible["request_count"].quantile(0.75)
duration_limit = eligible["median_hours"].quantile(0.75)

high_priority = eligible[
    (eligible["request_count"] >= volume_limit) &
    (eligible["median_hours"] >= duration_limit)
].sort_values("request_count", ascending=False)

print("Volume threshold:", volume_limit)
print("Duration threshold:", duration_limit)
save_result(high_priority, "priority_categories")

plt.scatter(eligible["request_count"], eligible["median_hours"], label="Categories")
plt.scatter(high_priority["request_count"], high_priority["median_hours"], label="High priority")
plt.xlabel("Request count")
plt.ylabel("Median resolution hours")
plt.title("Complaint Volume vs Resolution Time")
plt.legend()
save_chart("priority_categories")

print("\nAll 15 EDA investigations completed.")
