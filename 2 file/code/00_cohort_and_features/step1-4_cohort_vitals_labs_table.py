# =========================================================
# MIMIC-IV In-Hospital Mortality Prediction (First 24h)
# Colab Pipeline - Step by Step
# =========================================================

# ---------- STEP 0: Mount Drive & Setup ----------
from google.colab import drive
drive.mount('/content/drive')

import pandas as pd
import numpy as np

# UPDATE THIS to your MIMIC-IV folder path in Drive
BASE_PATH = '/content/drive/MyDrive/MIMIC-IV/'
HOSP = BASE_PATH + 'hosp/'
ICU = BASE_PATH + 'icu/'

# =========================================================
# STEP 1: Build Cohort (first ICU stay, adult, LOS >= 24h)
# =========================================================

patients = pd.read_csv(HOSP + 'patients.csv.gz',
                        usecols=['subject_id', 'gender', 'anchor_age'])

admissions = pd.read_csv(HOSP + 'admissions.csv.gz',
                          usecols=['subject_id', 'hadm_id', 'admittime',
                                   'dischtime', 'hospital_expire_flag',
                                   'admission_type', 'insurance'])

icustays = pd.read_csv(ICU + 'icustays.csv.gz',
                        usecols=['subject_id', 'hadm_id', 'stay_id',
                                 'intime', 'outtime', 'los'])

# Keep first ICU stay per hospital admission
icustays['intime'] = pd.to_datetime(icustays['intime'])
icustays = icustays.sort_values('intime')
first_stay = icustays.drop_duplicates(subset='hadm_id', keep='first')

# LOS >= 1 day (24h) to ensure full first-24h window available
first_stay = first_stay[first_stay['los'] >= 1]

# Merge cohort tables
cohort = first_stay.merge(admissions, on=['subject_id', 'hadm_id'], how='left')
cohort = cohort.merge(patients, on='subject_id', how='left')

# Adults only
cohort = cohort[cohort['anchor_age'] >= 18]

# Define 24h window boundaries
cohort['intime'] = pd.to_datetime(cohort['intime'])
cohort['window_end'] = cohort['intime'] + pd.Timedelta(hours=24)

print(f"Cohort size: {cohort.shape[0]} ICU stays")
cohort.to_csv('/content/cohort.csv', index=False)

# =========================================================
# STEP 2: Extract Vitals from chartevents (first 24h)
# =========================================================
# Common MIMIC-IV itemids for vitals (Metavision).
# VERIFY against d_items.csv.gz in your version before running at scale.

vital_itemids = {
    'heart_rate': [220045],
    'sbp': [220179, 220050],       # NBP systolic / Arterial systolic
    'dbp': [220180, 220051],       # NBP diastolic / Arterial diastolic
    'resp_rate': [220210],
    'spo2': [220277],
    'temp_c': [223762],            # Temperature Celsius
}

all_vital_ids = [i for ids in vital_itemids.values() for i in ids]
stay_ids = set(cohort['stay_id'])

# chartevents is LARGE - read in chunks and filter
chunks = []
chunksize = 2_000_000
usecols = ['stay_id', 'itemid', 'charttime', 'valuenum']

for chunk in pd.read_csv(ICU + 'chartevents.csv.gz',
                          usecols=usecols, chunksize=chunksize):
    filtered = chunk[chunk['itemid'].isin(all_vital_ids) &
                      chunk['stay_id'].isin(stay_ids)]
    if not filtered.empty:
        chunks.append(filtered)

vitals_raw = pd.concat(chunks, ignore_index=True)
vitals_raw['charttime'] = pd.to_datetime(vitals_raw['charttime'])

# Merge with cohort window to filter to first 24h only
vitals_raw = vitals_raw.merge(
    cohort[['stay_id', 'intime', 'window_end']], on='stay_id', how='left'
)
vitals_raw = vitals_raw[
    (vitals_raw['charttime'] >= vitals_raw['intime']) &
    (vitals_raw['charttime'] <= vitals_raw['window_end'])
]

# Map itemid -> vital name
id_to_name = {i: name for name, ids in vital_itemids.items() for i in ids}
vitals_raw['vital'] = vitals_raw['itemid'].map(id_to_name)

# Aggregate: mean, min, max, std per stay per vital
vitals_agg = vitals_raw.groupby(['stay_id', 'vital'])['valuenum'].agg(
    ['mean', 'min', 'max', 'std']
).reset_index()

vitals_pivot = vitals_agg.pivot(index='stay_id', columns='vital')
vitals_pivot.columns = ['_'.join(col) for col in vitals_pivot.columns]
vitals_pivot = vitals_pivot.reset_index()

vitals_pivot.to_csv('/content/vitals_features.csv', index=False)
print(f"Vitals feature table: {vitals_pivot.shape}")

# =========================================================
# STEP 3: Extract Labs from labevents (first 24h)
# =========================================================
# Common lab itemids - VERIFY against d_labitems.csv.gz

lab_itemids = {
    'creatinine': [50912],
    'bun': [51006],
    'sodium': [50983],
    'potassium': [50971],
    'bicarbonate': [50882],
    'wbc': [51301],
    'hemoglobin': [51222],
    'platelets': [51265],
    'glucose': [50931],
    'lactate': [50813],
}

all_lab_ids = [i for ids in lab_itemids.values() for i in ids]
hadm_ids = set(cohort['hadm_id'])

chunks = []
usecols = ['hadm_id', 'itemid', 'charttime', 'valuenum']

for chunk in pd.read_csv(HOSP + 'labevents.csv.gz',
                          usecols=usecols, chunksize=chunksize):
    filtered = chunk[chunk['itemid'].isin(all_lab_ids) &
                      chunk['hadm_id'].isin(hadm_ids)]
    if not filtered.empty:
        chunks.append(filtered)

labs_raw = pd.concat(chunks, ignore_index=True)
labs_raw['charttime'] = pd.to_datetime(labs_raw['charttime'])

# Merge with cohort window (join on hadm_id, use icu intime/window)
labs_raw = labs_raw.merge(
    cohort[['hadm_id', 'stay_id', 'intime', 'window_end']],
    on='hadm_id', how='left'
)
labs_raw = labs_raw[
    (labs_raw['charttime'] >= labs_raw['intime']) &
    (labs_raw['charttime'] <= labs_raw['window_end'])
]

id_to_name_lab = {i: name for name, ids in lab_itemids.items() for i in ids}
labs_raw['lab'] = labs_raw['itemid'].map(id_to_name_lab)

labs_agg = labs_raw.groupby(['stay_id', 'lab'])['valuenum'].agg(
    ['mean', 'min', 'max']
).reset_index()

labs_pivot = labs_agg.pivot(index='stay_id', columns='lab')
labs_pivot.columns = ['_'.join(col) for col in labs_pivot.columns]
labs_pivot = labs_pivot.reset_index()

labs_pivot.to_csv('/content/labs_features.csv', index=False)
print(f"Labs feature table: {labs_pivot.shape}")

# =========================================================
# STEP 4: Merge Everything into Final Modeling Table
# =========================================================

final_df = cohort[['stay_id', 'hadm_id', 'subject_id', 'anchor_age',
                    'gender', 'admission_type', 'hospital_expire_flag']]

final_df = final_df.merge(vitals_pivot, on='stay_id', how='left')
final_df = final_df.merge(labs_pivot, on='stay_id', how='left')

print(f"Final modeling table: {final_df.shape}")
print(f"Mortality rate: {final_df['hospital_expire_flag'].mean():.2%}")

final_df.to_csv('/content/drive/MyDrive/MIMIC-IV/mortality_modeling_table.csv',
                 index=False)
print("Saved final table to Drive.")

# NEXT STEP (Step 5): missing value handling + train/test split + modeling
# (Logistic Regression, Random Forest, XGBoost, LightGBM)
# We'll do this once you confirm the feature table looks good.
