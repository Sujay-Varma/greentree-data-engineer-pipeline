import pandas as pd
import os
from zoneinfo import ZoneInfo

# Folder paths
DATA_PATH = "data"
PROFILING_PATH = "profiling"
CLEANED_PATH = "cleaned"
OUTPUT_PATH = "output"


# Mapping of logical table names to CSV filenames
TABLE_FILES = {
    "lead_log": "lead_log.csv",
    "paid_transactions": "paid_transactions.csv",
    "referral_rewards": "referral_rewards.csv",
    "user_logs": "user_logs.csv",
    "user_referral_logs": "user_referral_logs.csv",
    "user_referral_statuses": "user_referral_statuses.csv",
    "user_referrals": "user_referrals.csv",
}

def load_csv(file_name: str) -> pd.DataFrame:
    """
    Load a CSV file from the data folder into a pandas DataFrame.
    """
    file_path = os.path.join(DATA_PATH, file_name)
    print(f"\n📂 Loading {file_path} ...")
    df = pd.read_csv(file_path)
    print(f"   → Loaded {len(df)} rows and {len(df.columns)} columns.")
    return df

def profile_dataframe(df: pd.DataFrame, table_name: str) -> pd.DataFrame:
    """
    Create a profiling summary for a DataFrame:
    - column name
    - data type
    - number of null values
    - number of distinct values
    """
    summary_rows = []

    for col in df.columns:
        null_count = df[col].isna().sum()
        distinct_count = df[col].nunique(dropna=True)
        dtype = str(df[col].dtype)

        summary_rows.append({
            "column_name": col,
            "data_type": dtype,
            "null_count": null_count,
            "distinct_count": distinct_count,
        })

    summary_df = pd.DataFrame(summary_rows)
    return summary_df

def save_profiling_report(summary_df: pd.DataFrame, table_name: str) -> None:
    """
    Save the profiling summary to the profiling folder as a CSV file.
    """
    os.makedirs(PROFILING_PATH, exist_ok=True)  # make sure folder exists

    output_file = os.path.join(PROFILING_PATH, f"{table_name}_profiling.csv")
    summary_df.to_csv(output_file, index=False)
    print(f"   ✅ Profiling saved to: {output_file}")

def run_profiling():
    """
    Run profiling for all tables defined in TABLE_FILES.
    """
    print("🔍 Starting data profiling for all tables...")

    for table_name, file_name in TABLE_FILES.items():
        print(f"\n===== Profiling table: {table_name} =====")
        df = load_csv(file_name)
        summary_df = profile_dataframe(df, table_name)
        save_profiling_report(summary_df, table_name)

    print("\n🎉 Profiling completed for all tables.")
    print(f"Check the '{PROFILING_PATH}' folder for the output CSV files.")


#CLEANED_PATH = "cleaned"

def convert_datetime_columns(df: pd.DataFrame, datetime_columns: list) -> pd.DataFrame:
    """
    Convert specific columns to datetime if they exist in the DataFrame.
    """
    for col in datetime_columns:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce")
    return df

def convert_utc_to_local(df: pd.DataFrame, time_col: str, tz_col: str) -> pd.DataFrame:
    """
    Convert a UTC datetime column to local time using a timezone column.
    - time_col: name of the datetime column (already parsed as datetime)
    - tz_col: name of the column that holds timezone strings like 'Asia/Jakarta'
    """
    if time_col not in df.columns or tz_col not in df.columns:
        # Nothing to do if either column is missing
        return df

    def _convert_row(row):
        ts = row[time_col]
        tz_name = row[tz_col]

        if pd.isna(ts) or pd.isna(tz_name):
            return ts

        try:
            # If the timestamp is naive (no timezone), assume it's UTC
            if ts.tzinfo is None:
                ts = ts.tz_localize("UTC")
            # Convert to the target timezone
            return ts.astimezone(ZoneInfo(str(tz_name)))
        except Exception:
            # If anything goes wrong (bad timezone string, etc.), keep original
            return ts

    df[time_col] = df.apply(_convert_row, axis=1)
    return df


def clean_string_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Apply InitCap (title case) to appropriate string columns.
    We SKIP columns that look like IDs, phone numbers, club names, or timezones.
    """
    for col in df.columns:
        if df[col].dtype == "object":
            col_lower = col.lower()

            # skip id-like, phone-like, club, timezone columns
            if (
                "id" in col_lower
                or "phone" in col_lower
                or "number" in col_lower
                or "club" in col_lower
                or "timezone" in col_lower
            ):
                continue

            # Apply InitCap safely (ignore nulls)
            df[col] = df[col].astype(str).str.title()

    return df

def handle_missing_values(df: pd.DataFrame, table_name: str) -> pd.DataFrame:
    """
    Handle missing values.
    For most tables, we drop rows with any nulls.
    But for the main fact table 'user_referrals', we KEEP all rows
    and handle nulls later when building the final report.
    """
    if table_name == "user_referrals":
        print("   → Skipping dropping rows for user_referrals to keep all 46 referrals. Nulls will be handled later.")
        return df

    before = len(df)
    df = df.dropna()
    after = len(df)
    print(f"   → Dropped {before - after} rows due to null values.")
    return df


def clean_table(df: pd.DataFrame, table_name: str) -> pd.DataFrame:
    """
    Perform all cleaning steps for a given table.
    - Convert datetime-like columns
    - Convert UTC datetimes to local time where timezone is available
    - Clean string columns
    - Handle missing values
    """
    # Define datetime columns per table (based on the spec)
    datetime_cols_by_table = {
        "lead_log": ["created_at"],
        "paid_transactions": ["transaction_at"],
        "referral_rewards": ["created_at"],
        "user_logs": ["membership_expired_date"],
        "user_referral_logs": ["created_at"],
        "user_referral_statuses": ["created_at"],
        "user_referrals": ["referral_at", "updated_at"],
    }

    # Define which datetime columns should be converted using which timezone columns
    timezone_cols_by_table = {
        # table_name: { time_col: timezone_col }
        "lead_log": {"created_at": "timezone_location"},
        "paid_transactions": {"transaction_at": "timezone_transaction"},
        "user_logs": {"membership_expired_date": "timezone_homeclub"},
        # Others (like user_referrals) will be handled later via joins
    }

    datetime_columns = datetime_cols_by_table.get(table_name, [])

    print(f"   → Converting datetime columns for {table_name}: {datetime_columns}")
    df = convert_datetime_columns(df, datetime_columns)

    # Timezone conversion (UTC → local) where mapping exists
    tz_mapping = timezone_cols_by_table.get(table_name, {})
    if tz_mapping:
        for time_col, tz_col in tz_mapping.items():
            print(f"   → Converting {time_col} from UTC to local using {tz_col} for {table_name}...")
            df = convert_utc_to_local(df, time_col, tz_col)

    print(f"   → Cleaning string columns for {table_name}...")
    df = clean_string_columns(df)

    print(f"   → Handling missing values for {table_name}...")
    df = handle_missing_values(df, table_name)

    return df


def save_cleaned_table(df: pd.DataFrame, table_name: str) -> None:
    """
    Save the cleaned table to the 'cleaned' folder as CSV.
    """
    os.makedirs(CLEANED_PATH, exist_ok=True)
    output_file = os.path.join(CLEANED_PATH, f"{table_name}_cleaned.csv")
    df.to_csv(output_file, index=False)
    print(f"   ✅ Cleaned table saved to: {output_file}")

def run_cleaning():
    """
    Run cleaning for all tables and save cleaned versions.
    """
    print("\n🧹 Starting data cleaning for all tables...")

    for table_name, file_name in TABLE_FILES.items():
        print(f"\n===== Cleaning table: {table_name} =====")
        df = load_csv(file_name)
        cleaned_df = clean_table(df, table_name)
        save_cleaned_table(cleaned_df, table_name)

    print("\n🎉 Data cleaning completed for all tables.")
    print(f"Check the '{CLEANED_PATH}' folder for cleaned CSV files.")

#OUTPUT_PATH = "output"

def load_cleaned_table(table_name: str, parse_dates: list | None = None) -> pd.DataFrame:
    """
    Load a cleaned CSV from the 'cleaned' folder.
    Optionally parse specific columns as datetime.
    """
    file_path = os.path.join(CLEANED_PATH, f"{table_name}_cleaned.csv")
    print(f"\n📂 Loading cleaned table: {file_path}")
    df = pd.read_csv(file_path, parse_dates=parse_dates)
    print(f"   → Loaded {len(df)} rows and {len(df.columns)} columns from cleaned {table_name}.")
    return df

def build_master_referrals() -> pd.DataFrame:
    """
    Build a master referral dataset by joining all relevant tables.
    Base table: user_referrals (46 rows).
    """

    # 1️⃣ Base: user_referrals
    user_referrals = load_cleaned_table(
        "user_referrals",
        parse_dates=["referral_at", "updated_at"]
    )

    # 2️⃣ Join referral status description
    # user_referral_statuses: id, description, created_at
    statuses = load_cleaned_table(
        "user_referral_statuses",
        parse_dates=["created_at"]
    ).rename(columns={
        "id": "user_referral_status_id_join",
        "description": "referral_status"
    })

    user_referrals = user_referrals.merge(
        statuses[["user_referral_status_id_join", "referral_status"]],
        left_on="user_referral_status_id",
        right_on="user_referral_status_id_join",
        how="left"
    ).drop(columns=["user_referral_status_id_join"])

    # 3️⃣ Join referral_rewards: reward_value, reward_type
    rewards = load_cleaned_table(
        "referral_rewards",
        parse_dates=["created_at"]
    ).rename(columns={
        "id": "referral_reward_id_join",
        "created_at": "reward_created_at"
    })

    user_referrals = user_referrals.merge(
        rewards[["referral_reward_id_join", "reward_value", "reward_type", "reward_created_at"]],
        left_on="referral_reward_id",
        right_on="referral_reward_id_join",
        how="left"
    ).drop(columns=["referral_reward_id_join"])

    # 4️⃣ Join paid_transactions: status, type, at, location
    paid_tx = load_cleaned_table(
    "paid_transactions",
    parse_dates=["transaction_at"]
    )

    # Ensure one row per transaction_id (keep latest based on transaction_at)
    paid_tx_sorted = paid_tx.sort_values("transaction_at")
    paid_tx_dedup = paid_tx_sorted.drop_duplicates(subset=["transaction_id"], keep="last")

    user_referrals = user_referrals.merge(
        paid_tx_dedup[["transaction_id", "transaction_status", "transaction_at", "transaction_location", "transaction_type"]],
        on="transaction_id",
        how="left"
    )


    # 5️⃣ Join referrer user details from user_logs
    # user_logs: id, user_id, name, phone_number, homeclub, timezone_homeclub, membership_expired_date, is_deleted
    user_logs = load_cleaned_table(
    "user_logs",
    parse_dates=["membership_expired_date"]
    )

    # Keep only the latest record per user_id (based on membership_expired_date)
    user_logs_sorted = user_logs.sort_values("membership_expired_date")
    user_logs_dedup = user_logs_sorted.drop_duplicates(subset=["user_id"], keep="last")

    user_logs_subset = user_logs_dedup[[
        "user_id",
        "name",
        "phone_number",
        "homeclub",
        "membership_expired_date",
        "is_deleted"
    ]].rename(columns={
        "name": "referrer_name",
        "phone_number": "referrer_phone_number",
        "homeclub": "referrer_homeclub"
    })

    user_referrals = user_referrals.merge(
        user_logs_subset,
        left_on="referrer_id",
        right_on="user_id",
        how="left"
    ).drop(columns=["user_id"])


    # 6️⃣ Join aggregated reward info from user_referral_logs
    # user_referral_logs: id, user_referral_id, source_transaction_id, created_at, is_reward_granted
    referral_logs = load_cleaned_table(
        "user_referral_logs",
        parse_dates=["created_at"]
    )

    # is_reward_granted flag per referral
    reward_flag = referral_logs.groupby("user_referral_id")["is_reward_granted"].max().reset_index()
    reward_flag = reward_flag.rename(columns={"is_reward_granted": "is_reward_granted_flag"})

    # reward_granted_at: latest created_at where is_reward_granted == True
    granted_rows = referral_logs[referral_logs["is_reward_granted"] == True]
    reward_times = (
        granted_rows.groupby("user_referral_id")["created_at"].max().reset_index()
        .rename(columns={"created_at": "reward_granted_at"})
    )

    logs_agg = reward_flag.merge(reward_times, on="user_referral_id", how="left")

    user_referrals = user_referrals.merge(
        logs_agg,
        left_on="referral_id",
        right_on="user_referral_id",
        how="left"
    ).drop(columns=["user_referral_id"])

    # 7️⃣ Join lead_log to get source_category for 'Lead' referrals
    # lead_log: id, lead_id, source_category, created_at, preferred_location, timezone_location, current_status
    lead_log = load_cleaned_table(
    "lead_log",
    parse_dates=["created_at"]
    )

    # Keep only the latest log per lead_id (based on created_at)
    lead_sorted = lead_log.sort_values("created_at")
    lead_dedup = lead_sorted.drop_duplicates(subset=["lead_id"], keep="last")

    leads_subset = lead_dedup[["lead_id", "source_category"]].rename(
        columns={"source_category": "lead_source_category"}
    )

    user_referrals = user_referrals.merge(
        leads_subset,
        left_on="referee_id",    # assumption: referee_id corresponds to lead_id for Lead referrals
        right_on="lead_id",
        how="left"
    ).drop(columns=["lead_id"])


    # 8️⃣ Derive referral_source_category according to CASE logic
    def compute_referral_source_category(row):
        src = row.get("referral_source")
        if src == "User Sign Up":
            return "Online"
        elif src == "Draft Transaction":
            return "Offline"
        elif src == "Lead":
            # Use category from lead_log (may be NaN if no match)
            return row.get("lead_source_category")
        else:
            return None

    user_referrals["referral_source_category"] = user_referrals.apply(
        compute_referral_source_category,
        axis=1
    )

    print(f"\n✅ Master referrals dataset built with {len(user_referrals)} rows and {len(user_referrals.columns)} columns.")
    return user_referrals

def add_business_logic_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add:
    - num_reward_days: days between referral_at and reward_granted_at
    - is_business_logic_valid: True/False based on business rules
    """

    df = df.copy()

    # 1) Normalize datetime columns: parse all as UTC-aware timestamps
    datetime_cols = [
        "referral_at",
        "updated_at",
        "transaction_at",
        "reward_granted_at",
        "membership_expired_date",
    ]

    for col in datetime_cols:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], utc=True, errors="coerce")

    # 2) Create a numeric reward value column (handles things like "20 Days")
    if "reward_value" in df.columns:
        # Extract the first number from the string, e.g. "20 Days" -> "20"
        reward_numeric = (
            df["reward_value"]
            .astype(str)
            .str.extract(r"(\d+\.?\d*)", expand=False)
        )
        df["reward_value_numeric"] = pd.to_numeric(reward_numeric, errors="coerce")
    else:
        df["reward_value_numeric"] = pd.NA

    # 3) num_reward_days (works with tz-aware timestamps)
    def compute_num_reward_days(row):
        ref_at = row.get("referral_at")
        reward_at = row.get("reward_granted_at")
        if pd.isna(ref_at) or pd.isna(reward_at):
            return None
        try:
            delta = reward_at - ref_at
            return delta.days
        except Exception:
            return None

    df["num_reward_days"] = df.apply(compute_num_reward_days, axis=1)

    # 4) is_business_logic_valid
    def compute_is_valid(row):
        rv_num = row.get("reward_value_numeric")
        status = row.get("referral_status")
        tx_id = row.get("transaction_id")
        tx_status = row.get("transaction_status")
        tx_type = row.get("transaction_type")
        ref_at = row.get("referral_at")
        tx_at = row.get("transaction_at")
        membership_exp = row.get("membership_expired_date")
        is_deleted = row.get("is_deleted")
        reward_granted = row.get("is_reward_granted_flag")

        # helper flags
        reward_assigned = pd.notna(rv_num) and rv_num > 0
        has_tx = pd.notna(tx_id)
        paid_tx = pd.notna(tx_status) and str(tx_status).lower() == "paid"
        new_tx = pd.notna(tx_type) and str(tx_type).lower() == "new"

        # safe datetime comparisons (all UTC-aware)
        def later(a, b):
            return pd.notna(a) and pd.notna(b) and a > b

        def same_month(a, b):
            return (
                pd.notna(a) and pd.notna(b)
                and a.year == b.year
                and a.month == b.month
            )

        # ----- VALID CONDITIONS -----
        cond_valid1 = (
            reward_assigned
            and status == "Berhasil"
            and has_tx
            and paid_tx
            and new_tx
            and later(tx_at, ref_at)
            and same_month(tx_at, ref_at)
            and pd.notna(membership_exp) and membership_exp >= ref_at
            and (is_deleted is False)
            and (reward_granted is True)
        )

        cond_valid2 = (
            status in ["Menunggu", "Tidak Berhasil"]
            and not reward_assigned  # no reward value
        )

        # ----- INVALID CONDITIONS -----
        invalid1 = reward_assigned and status != "Berhasil"

        invalid2 = reward_assigned and not has_tx

        invalid3 = (
            not reward_assigned
            and has_tx
            and paid_tx
            and later(tx_at, ref_at)
        )

        invalid4 = (
            status == "Berhasil"
            and not reward_assigned  # reward_value is null or 0
        )

        invalid5 = (
            pd.notna(ref_at)
            and pd.notna(tx_at)
            and tx_at < ref_at
        )

        if invalid1 or invalid2 or invalid3 or invalid4 or invalid5:
            return False

        if cond_valid1 or cond_valid2:
            return True

        # default: treat as invalid if none of the valid rules hit
        return False

    df["is_business_logic_valid"] = df.apply(compute_is_valid, axis=1)

    return df


def build_final_report(master_df: pd.DataFrame) -> pd.DataFrame:
    """
    Take the master referrals dataset, add business logic columns,
    and select/rename columns to match the expected final report.
    """
    df = add_business_logic_columns(master_df).copy()

    # Create a simple integer ID for report rows
    df = df.reset_index(drop=True)
    df["referral_details_id"] = df.index + 1

    # Desired column order based on the spec
    final_columns = [
        "referral_details_id",
        "referral_id",
        "referral_source",
        "referral_source_category",
        "referral_at",
        "referrer_id",
        "referrer_name",
        "referrer_phone_number",
        "referrer_homeclub",
        "referee_id",
        "referee_name",
        "referee_phone",
        "referral_status",
        "num_reward_days",
        "transaction_id",
        "transaction_status",
        "transaction_at",
        "transaction_location",
        "transaction_type",
        "updated_at",
        "reward_granted_at",
        "is_business_logic_valid",
    ]

    # Keep only columns that actually exist (for safety)
    existing_cols = [c for c in final_columns if c in df.columns]
    final_df = df[existing_cols]

    return final_df


def run_build_master_referrals():
    """
    Build master referrals dataset and final report, and save both.
    """
    master_df = build_master_referrals()
    os.makedirs(OUTPUT_PATH, exist_ok=True)

    # Save raw master joined dataset (useful for debugging)
    master_file = os.path.join(OUTPUT_PATH, "master_referrals.csv")
    master_df.to_csv(master_file, index=False)
    print(f"📄 Master referrals CSV saved to: {master_file}")

    # Build and save final report with business logic
    final_df = build_final_report(master_df)
    final_file = os.path.join(OUTPUT_PATH, "final_report.csv")
    final_df.to_csv(final_file, index=False)
    print(f"📄 Final report CSV saved to: {final_file}")



if __name__ == "__main__":
    #run_profiling()
    # First, we could run profiling (optional once it's done)
    # run_profiling()

    # Now, run cleaning
    # 1) Clean all raw tables (you can comment this out later if not needed every run)
    run_cleaning()

    # 2) Build the master joined referrals dataset
    run_build_master_referrals()
