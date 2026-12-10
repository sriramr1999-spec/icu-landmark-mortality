# =========================================================
# STEP 7: OASIS Score Extraction (official mimic-code logic)
# Reference: Johnson AE, Kramer AA, Clifford GD. Crit Care Med 2013;41(7):1711-8.
# =========================================================

# ---------- 7A: GCS + Mean BP from chartevents (first 24h) ----------

gcs_itemids = {'gcs_eye': 220739, 'gcs_verbal': 223900, 'gcs_motor': 223901}
mbp_itemids = [220052, 220181, 225312]   # Arterial MBP, NBP MBP, ART MBP

extra_ids = list(gcs_itemids.values()) + mbp_itemids
stay_ids = set(cohort['stay_id'])

chunks = []
usecols = ['stay_id', 'itemid', 'charttime', 'valuenum']

for chunk in pd.read_csv(ICU + 'chartevents.csv.gz',
                          usecols=usecols, chunksize=chunksize):
    filtered = chunk[chunk['itemid'].isin(extra_ids) &
                      chunk['stay_id'].isin(stay_ids)]
    if not filtered.empty:
        chunks.append(filtered)

extra_raw = pd.concat(chunks, ignore_index=True)
extra_raw['charttime'] = pd.to_datetime(extra_raw['charttime'])

extra_raw = extra_raw.merge(
    cohort[['stay_id', 'intime', 'window_end']], on='stay_id', how='left'
)
extra_raw = extra_raw[
    (extra_raw['charttime'] >= extra_raw['intime']) &
    (extra_raw['charttime'] <= extra_raw['window_end'])
]

# ---- Mean BP: min/max over first 24h ----
mbp_raw = extra_raw[extra_raw['itemid'].isin(mbp_itemids)]
mbp_agg = mbp_raw.groupby('stay_id')['valuenum'].agg(mbp_min='min', mbp_max='max').reset_index()

# ---- GCS: combine components per charttime, then take min total over window ----
gcs_raw = extra_raw[extra_raw['itemid'].isin(gcs_itemids.values())].copy()
id_to_gcs = {v: k for k, v in gcs_itemids.items()}
gcs_raw['component'] = gcs_raw['itemid'].map(id_to_gcs)

gcs_wide = gcs_raw.pivot_table(index=['stay_id', 'charttime'],
                                 columns='component', values='valuenum').reset_index()
gcs_wide = gcs_wide.sort_values(['stay_id', 'charttime'])

# Forward-fill components within each stay (standard approach - components
# aren't always charted simultaneously)
gcs_wide[['gcs_eye', 'gcs_verbal', 'gcs_motor']] = (
    gcs_wide.groupby('stay_id')[['gcs_eye', 'gcs_verbal', 'gcs_motor']].ffill()
)

# If verbal is missing (commonly due to intubation), assume normal (5) -
# a widely used approximation in MIMIC mortality-prediction literature
# (documented limitation - see Discussion/Methods)
gcs_wide['gcs_verbal'] = gcs_wide['gcs_verbal'].fillna(5)
gcs_wide['gcs_total'] = gcs_wide[['gcs_eye', 'gcs_verbal', 'gcs_motor']].sum(axis=1, min_count=1)

gcs_min = gcs_wide.groupby('stay_id')['gcs_total'].min().reset_index()
gcs_min.columns = ['stay_id', 'gcs_min']

print(f"MBP data: {mbp_agg.shape}, GCS data: {gcs_min.shape}")

# =========================================================
# 7B: Urine Output (first 24h) from outputevents
# =========================================================

urine_itemids = [226559, 226560, 226561, 226584, 226563,
                  226564, 226565, 226557, 226558, 226567]

chunks = []
usecols = ['stay_id', 'itemid', 'charttime', 'value']

for chunk in pd.read_csv(ICU + 'outputevents.csv.gz',
                          usecols=usecols, chunksize=chunksize):
    filtered = chunk[chunk['itemid'].isin(urine_itemids) &
                      chunk['stay_id'].isin(stay_ids)]
    if not filtered.empty:
        chunks.append(filtered)

urine_raw = pd.concat(chunks, ignore_index=True)
urine_raw['charttime'] = pd.to_datetime(urine_raw['charttime'])

urine_raw = urine_raw.merge(
    cohort[['stay_id', 'intime', 'window_end']], on='stay_id', how='left'
)
urine_raw = urine_raw[
    (urine_raw['charttime'] >= urine_raw['intime']) &
    (urine_raw['charttime'] <= urine_raw['window_end'])
]

urine_agg = urine_raw.groupby('stay_id')['value'].sum().reset_index()
urine_agg.columns = ['stay_id', 'urineoutput']

print(f"Urine output data: {urine_agg.shape}")

# =========================================================
# 7C: Mechanical Ventilation (first 24h) from procedureevents
# =========================================================

vent_itemid = 225792  # Invasive Ventilation

proc = pd.read_csv(ICU + 'procedureevents.csv.gz',
                    usecols=['stay_id', 'itemid', 'starttime', 'endtime'])
proc = proc[(proc['itemid'] == vent_itemid) & (proc['stay_id'].isin(stay_ids))]
proc['starttime'] = pd.to_datetime(proc['starttime'])

proc = proc.merge(cohort[['stay_id', 'intime', 'window_end']], on='stay_id', how='left')
proc_in_window = proc[
    (proc['starttime'] >= proc['intime']) & (proc['starttime'] <= proc['window_end'])
]

vent_flag = proc_in_window[['stay_id']].drop_duplicates()
vent_flag['mechvent'] = 1

print(f"Ventilated stays (first 24h): {vent_flag.shape[0]}")

# =========================================================
# 7D: Assemble OASIS Components + Compute Score
# =========================================================

oasis_df = cohort[['stay_id', 'hadm_id', 'anchor_age', 'admission_type',
                    'intime']].copy()
oasis_df = oasis_df.merge(admissions[['hadm_id', 'admittime']], on='hadm_id', how='left')
oasis_df['admittime'] = pd.to_datetime(oasis_df['admittime'])
oasis_df['intime'] = pd.to_datetime(oasis_df['intime'])

# Pre-ICU LOS in minutes
oasis_df['preiculos'] = (oasis_df['intime'] - oasis_df['admittime']).dt.total_seconds() / 60.0

oasis_df = oasis_df.merge(gcs_min, on='stay_id', how='left')
oasis_df = oasis_df.merge(mbp_agg, on='stay_id', how='left')

# Pull min/max vitals straight from the saved vitals_pivot table
# (columns are named like 'min_heart_rate', 'max_heart_rate', etc.)
vp = vitals_pivot.rename(columns={
    'min_heart_rate': 'heart_rate_min', 'max_heart_rate': 'heart_rate_max',
    'min_resp_rate': 'resp_rate_min', 'max_resp_rate': 'resp_rate_max',
    'min_temp_c': 'temperature_min', 'max_temp_c': 'temperature_max',
})
vp_cols = ['stay_id', 'heart_rate_min', 'heart_rate_max',
           'resp_rate_min', 'resp_rate_max', 'temperature_min', 'temperature_max']
vp_cols = [c for c in vp_cols if c in vp.columns]  # guard against naming mismatch

oasis_df = oasis_df.merge(vp[vp_cols], on='stay_id', how='left')
oasis_df = oasis_df.merge(urine_agg, on='stay_id', how='left')
oasis_df = oasis_df.merge(vent_flag, on='stay_id', how='left')
oasis_df['mechvent'] = oasis_df['mechvent'].fillna(0)

# Elective surgery (APPROXIMATED - no services table available)
oasis_df['electivesurgery'] = np.where(oasis_df['admission_type'] == 'ELECTIVE', 1, 0)

# ---- Component scores (exact mimic-code cutoffs) ----

def preiculos_score(x):
    if pd.isna(x): return 0
    if x < 10.2: return 5
    if x < 297: return 3
    if x < 1440: return 0
    if x < 18708: return 2
    return 1

def age_score(x):
    if pd.isna(x): return 0
    if x < 24: return 0
    if x <= 53: return 3
    if x <= 77: return 6
    if x <= 89: return 9
    return 7

def gcs_score(x):
    if pd.isna(x): return 0
    if x <= 7: return 10
    if x < 14: return 4
    if x == 14: return 3
    return 0

def hr_score(hr_min, hr_max):
    if pd.isna(hr_max): return 0
    if hr_max > 125: return 6
    if hr_min < 33: return 4
    if 107 <= hr_max <= 125: return 3
    if 89 <= hr_max <= 106: return 1
    return 0

def mbp_score(mbp_min, mbp_max):
    if pd.isna(mbp_min): return 0
    if mbp_min < 20.65: return 4
    if mbp_min < 51: return 3
    if mbp_max > 143.44: return 3
    if 51 <= mbp_min < 61.33: return 2
    return 0

def rr_score(rr_min, rr_max):
    if pd.isna(rr_min): return 0
    if rr_min < 6: return 10
    if rr_max > 44: return 9
    if rr_max > 30: return 6
    if rr_max > 22: return 1
    if rr_min < 13: return 1
    return 0

def temp_score(t_min, t_max):
    if pd.isna(t_max): return 0
    if t_max > 39.88: return 6
    if 33.22 <= t_min <= 35.93: return 4
    if 33.22 <= t_max <= 35.93: return 4
    if t_min < 33.22: return 3
    if 35.93 < t_min <= 36.39: return 2
    if 36.89 <= t_max <= 39.88: return 2
    return 0

def urine_score(x):
    if pd.isna(x): return 0
    if x < 671.09: return 10
    if x > 6896.80: return 8
    if 671.09 <= x <= 1426.99: return 5
    if 1427.00 <= x <= 2544.14: return 1
    return 0

oasis_df['preiculos_score'] = oasis_df['preiculos'].apply(preiculos_score)
oasis_df['age_score'] = oasis_df['anchor_age'].apply(age_score)
oasis_df['gcs_score'] = oasis_df['gcs_min'].apply(gcs_score)
oasis_df['hr_score'] = oasis_df.apply(lambda r: hr_score(r['heart_rate_min'], r['heart_rate_max']), axis=1)
oasis_df['mbp_score'] = oasis_df.apply(lambda r: mbp_score(r['mbp_min'], r['mbp_max']), axis=1)
oasis_df['rr_score'] = oasis_df.apply(lambda r: rr_score(r['resp_rate_min'], r['resp_rate_max']), axis=1)
oasis_df['temp_score'] = oasis_df.apply(lambda r: temp_score(r['temperature_min'], r['temperature_max']), axis=1)
oasis_df['urine_score'] = oasis_df['urineoutput'].apply(urine_score)
oasis_df['mechvent_score'] = np.where(oasis_df['mechvent'] == 1, 9, 0)
oasis_df['electivesurgery_score'] = np.where(oasis_df['electivesurgery'] == 1, 0, 6)

oasis_df['oasis'] = (oasis_df['preiculos_score'] + oasis_df['age_score'] +
                      oasis_df['gcs_score'] + oasis_df['hr_score'] +
                      oasis_df['mbp_score'] + oasis_df['rr_score'] +
                      oasis_df['temp_score'] + oasis_df['urine_score'] +
                      oasis_df['mechvent_score'] + oasis_df['electivesurgery_score'])

# Official OASIS -> mortality probability formula (from mimic-code)
oasis_df['oasis_prob'] = 1 / (1 + np.exp(-(-6.1746 + 0.1275 * oasis_df['oasis'])))

print(f"OASIS computed for {oasis_df.shape[0]} stays")
print(oasis_df[['stay_id', 'oasis', 'oasis_prob']].describe())

oasis_df.to_csv(BASE_PATH + 'outputs/oasis_scores.csv', index=False)
print("Saved OASIS scores to Drive.")
