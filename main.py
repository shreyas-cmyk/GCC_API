import os
from typing import Dict, Any, List

import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import create_engine
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is missing. Add it in .env or Render Environment Variables.")

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=300
)

app = FastAPI(
    title="GCC Timeline API",
    version="1.0.0",
    description="API for company-wise center count and city geography change using centers_consolidated table."
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def normalize_timeline(row):
    """
    Final timeline bucket:
    Till 2023, 2024, 2025, Upcoming, Non Operational
    """

    status = str(row.get("status_cd", "")).strip()
    timeline = row.get("new_time_line")

    if pd.isna(timeline) or str(timeline).strip() == "":
        if status == "Upcoming":
            return "Upcoming"

        if status == "Non Operational":
            return "Non Operational"

        return "Till 2023"

    timeline = str(timeline).strip()

    valid_buckets = [
        "Till 2023",
        "2024",
        "2025",
        "Upcoming",
        "Non Operational"
    ]

    if timeline in valid_buckets:
        return timeline

    return "Till 2023"


def fetch_all_data() -> pd.DataFrame:
    query = """
        SELECT
            account_global_legal_name,
            cn_unique_key,
            status_cd,
            new_time_line,
            city_cd,
            state_cd,
            country_cd
        FROM centers_consolidated;
    """

    df = pd.read_sql(query, engine)

    if df.empty:
        return df

    df["account_global_legal_name"] = (
        df["account_global_legal_name"]
        .fillna("")
        .astype(str)
        .str.strip()
    )

    df["cn_unique_key"] = (
        df["cn_unique_key"]
        .fillna("")
        .astype(str)
        .str.strip()
    )

    df["city_cd"] = (
        df["city_cd"]
        .fillna("")
        .astype(str)
        .str.strip()
    )

    df = df[df["account_global_legal_name"] != ""]
    df["timeline_bucket"] = df.apply(normalize_timeline, axis=1)

    return df


def fetch_company_data(company_name: str) -> pd.DataFrame:
    query = """
        SELECT
            account_global_legal_name,
            cn_unique_key,
            status_cd,
            new_time_line,
            city_cd,
            state_cd,
            country_cd
        FROM centers_consolidated
        WHERE LOWER(account_global_legal_name) = LOWER(%(company_name)s);
    """

    df = pd.read_sql(
        query,
        engine,
        params={"company_name": company_name}
    )

    if df.empty:
        return df

    df["account_global_legal_name"] = (
        df["account_global_legal_name"]
        .fillna("")
        .astype(str)
        .str.strip()
    )

    df["cn_unique_key"] = (
        df["cn_unique_key"]
        .fillna("")
        .astype(str)
        .str.strip()
    )

    df["city_cd"] = (
        df["city_cd"]
        .fillna("")
        .astype(str)
        .str.strip()
    )

    df["timeline_bucket"] = df.apply(normalize_timeline, axis=1)

    return df


def build_company_summary_from_df(df: pd.DataFrame, company_name: str) -> Dict[str, Any]:
    if df.empty:
        return {
            "company": company_name,
            "message": "No records found for this company"
        }

    buckets = [
        "Till 2023",
        "2024",
        "2025",
        "Upcoming",
        "Non Operational"
    ]

    center_count_change = {}
    city_bucket_map = {}

    for bucket in buckets:
        bucket_df = df[df["timeline_bucket"] == bucket]

        center_count_change[bucket] = int(
            bucket_df["cn_unique_key"].nunique()
        )

        city_bucket_map[bucket] = sorted(
            bucket_df[bucket_df["city_cd"] != ""]["city_cd"]
            .dropna()
            .unique()
            .tolist()
        )

    cumulative_center_count = {
        "Till 2023": center_count_change["Till 2023"],
        "Till 2024": center_count_change["Till 2023"] + center_count_change["2024"],
        "Till 2025": center_count_change["Till 2023"] + center_count_change["2024"] + center_count_change["2025"],
        "Upcoming": center_count_change["Upcoming"],
        "Non Operational": center_count_change["Non Operational"]
    }

    till_2023_cities = set(city_bucket_map["Till 2023"])
    cities_2024 = set(city_bucket_map["2024"])
    cities_2025 = set(city_bucket_map["2025"])
    upcoming_cities = set(city_bucket_map["Upcoming"])
    non_operational_cities = set(city_bucket_map["Non Operational"])

    city_geography_change = {
        "Till 2023": sorted(till_2023_cities),
        "2024 Added": sorted(cities_2024 - till_2023_cities),
        "2025 Added": sorted(cities_2025 - till_2023_cities - cities_2024),
        "Upcoming": sorted(upcoming_cities),
        "Non Operational": sorted(non_operational_cities)
    }

    return {
        "company": company_name,
        "center_count_incremental": center_count_change,
        "center_count_cumulative": cumulative_center_count,
        "city_geography_change": city_geography_change,
        "all_city_buckets": city_bucket_map,
        "total_rows_found": int(len(df))
    }


def build_company_summary(company_name: str) -> Dict[str, Any]:
    df = fetch_company_data(company_name)

    if df.empty:
        raise HTTPException(
            status_code=404,
            detail=f"No records found for company: {company_name}"
        )

    actual_company_name = df["account_global_legal_name"].dropna().iloc[0]

    return build_company_summary_from_df(df, actual_company_name)


@app.get("/")
def home():
    return {
        "message": "GCC Timeline API is running",
        "available_endpoints": [
            "/docs",
            "/companies",
            "/company-summary?company=Alphabet Inc.",
            "/company-center-count?company=Alphabet Inc.",
            "/company-city-geography?company=Alphabet Inc.",
            "/all-company-summaries"
        ]
    }


@app.get("/health")
def health_check():
    return {
        "status": "ok"
    }


@app.get("/companies")
def get_companies():
    df = fetch_all_data()

    if df.empty:
        return {
            "total_companies": 0,
            "companies": []
        }

    companies = sorted(
        df["account_global_legal_name"]
        .dropna()
        .unique()
        .tolist()
    )

    return {
        "total_companies": len(companies),
        "companies": companies
    }


@app.get("/company-summary")
def company_summary(
    company: str = Query(..., description="Exact company legal name")
):
    return build_company_summary(company)


@app.get("/company-center-count")
def company_center_count(
    company: str = Query(..., description="Exact company legal name")
):
    data = build_company_summary(company)

    return {
        "company": data["company"],
        "center_count_incremental": data["center_count_incremental"],
        "center_count_cumulative": data["center_count_cumulative"]
    }


@app.get("/company-city-geography")
def company_city_geography(
    company: str = Query(..., description="Exact company legal name")
):
    data = build_company_summary(company)

    return {
        "company": data["company"],
        "city_geography_change": data["city_geography_change"],
        "all_city_buckets": data["all_city_buckets"]
    }


@app.get("/all-company-summaries")
def all_company_summaries(
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of companies to return"),
    offset: int = Query(0, ge=0, description="Number of companies to skip")
):
    df = fetch_all_data()

    if df.empty:
        return {
            "total_companies": 0,
            "limit": limit,
            "offset": offset,
            "results": []
        }

    companies = sorted(
        df["account_global_legal_name"]
        .dropna()
        .unique()
        .tolist()
    )

    selected_companies = companies[offset: offset + limit]

    results: List[Dict[str, Any]] = []

    for company in selected_companies:
        company_df = df[df["account_global_legal_name"] == company]
        results.append(
            build_company_summary_from_df(company_df, company)
        )

    return {
        "total_companies": len(companies),
        "limit": limit,
        "offset": offset,
        "returned": len(results),
        "results": results
    }
