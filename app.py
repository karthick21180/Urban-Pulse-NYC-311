
import os
import pandas as pd
import streamlit as st
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

# 1. Page configuration
st.set_page_config(page_title="Urban Pulse", layout="wide")
st.title("Urban Pulse - NYC 311")
st.write("Citizen Complaint Intelligence and Resolution Analytics")

# 2. MySQL connection
password = os.getenv("MYSQL_PASSWORD")
if password is None:
    password = st.sidebar.text_input("MySQL Password", type="password")

if not password:
    st.info("Enter your MySQL password.")
    st.stop()

url = URL.create("mysql+pymysql", username="root",
                 password=password, host="localhost",
                 port=3306, database="urban_pulse_db")

engine = create_engine(url)

try:
    df = pd.read_sql("SELECT * FROM service_requests", engine)
except Exception:
    st.error("MySQL connection failed.")
    st.stop()
finally:
    engine.dispose()

df["created_date"] = pd.to_datetime(df["created_date"])
df = df.dropna(subset=["created_date"])

if df.empty:
    st.warning("No data available.")
    st.stop()

# 3. Sidebar navigation and filters
page = st.sidebar.radio("Navigation", [
    "Dashboard", "Complaint Analysis",
    "Resolution Analysis", "View Data"
])

borough = st.sidebar.multiselect("Borough", sorted(df["borough"].dropna().unique()))
complaint = st.sidebar.multiselect("Complaint Type", sorted(df["complaint_type"].dropna().unique()))
dates = st.sidebar.date_input("Date Range", (
    df["created_date"].min().date(), df["created_date"].max().date()
))

if len(dates) != 2:
    st.stop()

if borough:
    df = df[df["borough"].isin(borough)]

if complaint:
    df = df[df["complaint_type"].isin(complaint)]

df = df[df["created_date"].dt.date.between(dates[0], dates[1])]

if df.empty:
    st.warning("No matching records.")
    st.stop()

# 4. Valid resolution durations
valid = df[df["resolution_hours"] >= 0]
closed = df["closed_date"].notna()

# 5. Dashboard
if page == "Dashboard":
    c1, c2, c3, c4, c5 = st.columns(5)

    c1.metric("Total Requests", df["unique_key"].nunique())
    c2.metric("Closure Rate", f"{closed.mean()*100:.2f}%")
    c3.metric("Open Requests", (~closed).sum())

    if valid.empty:
        c4.metric("Median Resolution", "N/A")
        c5.metric("Over 72 Hours", "N/A")
    else:
        c4.metric("Median Resolution", f"{valid['resolution_hours'].median():.2f} hrs")
        c5.metric("Over 72 Hours", f"{(valid['resolution_hours'] > 72).mean()*100:.2f}%")

    st.subheader("Requests by Borough")
    st.bar_chart(df["borough"].value_counts())

    st.subheader("Monthly Request Trend - Sample")
    st.line_chart(df["created_month"].value_counts().sort_index())

# 6. Complaint analysis
elif page == "Complaint Analysis":
    st.subheader("Top 10 Complaints")
    st.bar_chart(df["complaint_type"].value_counts().head(10))

    st.subheader("Agency Workload")
    st.bar_chart(df["agency"].value_counts())

    st.subheader("Request Status")
    st.bar_chart(df["status"].value_counts())

    st.subheader("Hourly Demand")
    st.bar_chart(df["created_hour"].value_counts().sort_index())

# 7. Resolution analysis
elif page == "Resolution Analysis":
    if valid.empty:
        st.info("No valid resolution durations.")
    else:
        st.subheader("Descriptive Statistics")
        st.dataframe(valid["resolution_hours"].describe())

        st.subheader("Median Resolution by Complaint")
        st.bar_chart(valid.groupby("complaint_type")["resolution_hours"].median().nlargest(10))

        st.subheader("Median Resolution by Agency")
        st.bar_chart(valid.groupby("agency")["resolution_hours"].median())

    st.subheader("Closure Rate by Borough")
    st.bar_chart(closed.groupby(df["borough"]).mean() * 100)

# 8. View data
else:
    st.subheader("Filtered Service Requests")
    st.dataframe(df.head(100))

st.caption("Open requests means no recorded closure date. "
           "Closure does not indicate satisfaction. "
           "72 hours is not an official SLA.")

