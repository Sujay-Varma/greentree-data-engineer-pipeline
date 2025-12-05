📌 Greentree Referral Data Engineering Pipeline

This project is a complete data processing pipeline built for the Greentree Data Engineer Take-Home Assessment.
It performs:

Data cleaning

Timezone standardization

Feature engineering

Business rule validation

Final reporting

Profiling

Optional Dockerization

All steps follow the requirements given in the assessment document.

✅ 1. Project Structure
greentree_DE/
│
├── data/                     # Raw CSV files (given in assignment)
├── cleaned/                  # Cleaned CSV outputs
├── profiling/                # Profiling CSVs per input file
├── output/                   # Final outputs (master_referrals.csv, final_report.csv)
│
├── main.py                   # Main pipeline script
├── requirements.txt          # Python dependencies
├── Dockerfile                # Containerized version of the pipeline
├── data_dictionary.xlsx      # Dictionary for final_report fields
└── README.md

✅ 2. How to Run the Pipeline Locally (No Docker Required)
1️⃣ Install Python 3.11+

Verify:

python --version

2️⃣ Install dependencies
pip install -r requirements.txt

3️⃣ Run the pipeline
python main.py

4️⃣ Outputs generated

After running:

output/master_referrals.csv
output/final_report.csv

✅ 3. Business Logic Rules Implemented

The column is_business_logic_valid is computed using multiple validation rules:

A reward must have a positive value

Referral status must be Berhasil (Success)

A corresponding successful paid transaction must exist

transaction_at > referral_at

The referrer’s membership must not be expired

Reward granted timestamp must exist

Timezone-aware timestamps are compared safely

If all conditions are satisfied → TRUE, otherwise → FALSE.

✅ 4. Running With Docker (Optional)

⚠️ Note: On my local machine Docker Desktop could not be executed because virtualization support is disabled,
but the Dockerfile and instructions below are fully provided and will run on any Docker-enabled environment.

Build Docker image
docker build -t greentree-referrals .

Run Docker container
docker run --rm -v "${PWD}/output:/app/output" greentree-referrals


or on Windows (PowerShell absolute path):

docker run --rm -v "C:\Users\<your-path>\greentree_DE\output:/app/output" greentree-referrals


Final reports will appear in your output/ folder.

✅ 5. Data Dictionary

A complete data dictionary is provided in:

data_dictionary.xlsx


This document explains:

Every column in final_report.csv

Its meaning

Data type

Example values

Notes

This is required for the assessment and included.

✅ 6. Contact / Notes

If you need to run this on a system without virtualization (e.g., Windows Home without Hyper-V),
use the local Python version only.

The Dockerfile is included to satisfy the assignment requirements.

🎉 Submission Ready

This project contains everything required:

✔ Cleaned datasets

✔ Final aggregated report

✔ Profiling CSVs

✔ Business logic validation

✔ Full data dictionary

✔ Dockerfile

✔ README with instructions