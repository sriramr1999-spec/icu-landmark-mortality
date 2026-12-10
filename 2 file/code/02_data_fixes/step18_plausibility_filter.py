# %% [markdown]
# # Step 18 - Plausibility filter for vital signs and laboratory values
# Problem found: raw min/max included impossible values (e.g. max respiratory rate 7,000,400; max SpO2 9,765,430; negative blood pressures).
# Fix: drop readings outside wide physiological limits, rebuild the 20 vital features (temperature was already filtered in Step 13) and 30 lab features, and recompute the OASIS
# components that use them (heart rate, respiratory rate, mean blood pressure). Backups: `*_before_rangefix.csv`.
# After this, re-run Step 12 (all cells), then Step 17.

# %%
import numpy as np, pandas as pd, glob, shutil, os, time
BASE = '/content/drive/MyDrive/MIMIC_IV_project/outputs/'
hits = glob.glob('/content/drive/MyDrive/**/icu/chartevents.csv.gz', recursive=True); print(hits)
CHART = hits[0]; ICU_DIR = os.path.dirname(CHART); HOSP_DIR = os.path.join(os.path.dirname(ICU_DIR), 'hosp')
LAB = HOSP_DIR + '/labevents.csv.gz'; print(LAB, os.path.exists(LAB))
CHUNK = 2_000_000

final_df = pd.read_csv(BASE + 'mortality_modeling_table.csv')
oasis_df = pd.read_csv(BASE + 'oasis_scores.csv')
for f in ['mortality_modeling_table.csv', 'oasis_scores.csv']:
    b = BASE + f.replace('.csv', '_before_rangefix.csv')
    if not os.path.exists(b): shutil.copy(BASE + f, b)
icu = pd.read_csv(ICU_DIR + '/icustays.csv.gz', usecols=['stay_id', 'intime'], parse_dates=['intime'])
win = icu[icu['stay_id'].isin(final_df['stay_id'])].merge(final_df[['stay_id', 'hadm_id']], on='stay_id')
win['window_end'] = win['intime'] + pd.Timedelta(hours=24)

# %% [markdown]
# ## Limits (wide: they remove only physiologically impossible values)

# %%
VITALS = {  # name: (itemids, low, high)
 'heart_rate': ([220045], 20, 300), 'resp_rate': ([220210], 2, 80), 'spo2': ([220277], 50, 100),
 'sbp': ([220179, 220050], 30, 300), 'dbp': ([220180, 220051], 10, 200)}
MBP_IDS, MBP_LIM = [220052, 220181, 225312], (10, 250)       # used only for OASIS
LABS = {  # name: (itemid, low, high)
 'creatinine': (50912, 0.1, 30), 'bun': (51006, 1, 300), 'sodium': (50983, 90, 190), 'potassium': (50971, 1.5, 10),
 'bicarbonate': (50882, 2, 60), 'wbc': (51301, 0.1, 500), 'hemoglobin': (51222, 2, 25),
 'platelets': (51265, 1, 2000), 'glucose': (50931, 10, 2000), 'lactate': (50813, 0.1, 40)}
vid = {i: n for n, (ids, lo, hi) in VITALS.items() for i in ids}
all_v = list(vid) + MBP_IDS
print('Vitals/labs/MBP limits defined.')

# %% [markdown]
# ## A. Vital signs from chartevents (20-40 min)

# %%
def read_vitals(path):
    chunks, t0 = [], time.time(); stay_ids = set(win['stay_id'])
    for i, ch in enumerate(pd.read_csv(path, usecols=['stay_id', 'itemid', 'charttime', 'valuenum'], chunksize=CHUNK)):
        f = ch[ch['itemid'].isin(all_v) & ch['stay_id'].isin(stay_ids)]
        if not f.empty: chunks.append(f)
        if i % 20 == 0: print(f'chunk {i}, {time.time()-t0:.0f}s', flush=True)
    r = pd.concat(chunks, ignore_index=True); r['charttime'] = pd.to_datetime(r['charttime'])
    r = r.merge(win[['stay_id', 'intime', 'window_end']], on='stay_id')
    return r[(r['charttime'] >= r['intime']) & (r['charttime'] <= r['window_end'])]
vr = read_vitals(CHART)

def clean_vitals(vr):
    vr = vr.copy(); vr['var'] = vr['itemid'].map(vid); vr.loc[vr['itemid'].isin(MBP_IDS), 'var'] = 'mbp'
    lim = {n: (lo, hi) for n, (_, lo, hi) in VITALS.items()}; lim['mbp'] = MBP_LIM
    rows = []
    keep = pd.Series(False, index=vr.index)
    for n, (lo, hi) in lim.items():
        m = vr['var'] == n; ok = m & vr['valuenum'].between(lo, hi); keep |= ok
        rows.append((n, int(m.sum()), int((m & ~ok).sum())))
    print(pd.DataFrame(rows, columns=['variable', 'readings', 'removed']).assign(
        pct=lambda d: (100 * d.removed / d.readings).round(3)).to_string(index=False))
    return vr[keep]
vc = clean_vitals(vr)

# %% [markdown]
# ## B. Laboratory values from labevents (20-40 min)

# %%
def read_labs(path):
    ids = {v[0]: k for k, v in LABS.items()}; chunks, t0 = [], time.time(); hadm = set(win['hadm_id'])
    for i, ch in enumerate(pd.read_csv(path, usecols=['hadm_id', 'itemid', 'charttime', 'valuenum'], chunksize=CHUNK)):
        f = ch[ch['itemid'].isin(ids) & ch['hadm_id'].isin(hadm)]
        if not f.empty: chunks.append(f)
        if i % 20 == 0: print(f'chunk {i}, {time.time()-t0:.0f}s', flush=True)
    r = pd.concat(chunks, ignore_index=True); r['charttime'] = pd.to_datetime(r['charttime']); r['var'] = r['itemid'].map(ids)
    r = r.merge(win[['stay_id', 'hadm_id', 'intime', 'window_end']], on='hadm_id')
    return r[(r['charttime'] >= r['intime']) & (r['charttime'] <= r['window_end'])]
lr = read_labs(LAB)

def clean_labs(lr):
    rows, keep = [], pd.Series(False, index=lr.index)
    for n, (_, lo, hi) in LABS.items():
        m = lr['var'] == n; ok = m & lr['valuenum'].between(lo, hi); keep |= ok
        rows.append((n, int(m.sum()), int((m & ~ok).sum())))
    print(pd.DataFrame(rows, columns=['lab', 'results', 'removed']).assign(
        pct=lambda d: (100 * d.removed / d.results).round(3)).to_string(index=False))
    return lr[keep]
lc = clean_labs(lr)

# %% [markdown]
# ## C. Patch both files

# %%
def patch(final_df, oasis_df, vc, lc):
    va = vc[vc['var'] != 'mbp'].groupby(['stay_id', 'var'])['valuenum'].agg(['mean', 'min', 'max', 'std']).reset_index()
    la = lc.groupby(['stay_id', 'var'])['valuenum'].agg(['mean', 'min', 'max']).reset_index()
    feats = {}
    for df_, stats in [(va, ['mean', 'min', 'max', 'std']), (la, ['mean', 'min', 'max'])]:
        for s in stats:
            p = df_.pivot(index='stay_id', columns='var', values=s)
            for c in p.columns: feats[f'{s}_{c}'] = p[c]
    F = pd.DataFrame(feats).reset_index()
    cols = [c for c in F.columns if c != 'stay_id']
    old = [c for c in cols if c in final_df.columns]; assert len(old) == len(cols) == 50, (len(old), len(cols))
    new = final_df.drop(columns=cols).merge(F, on='stay_id', how='left')[final_df.columns]
    # OASIS components
    mb = vc[vc['var'] == 'mbp'].groupby('stay_id')['valuenum'].agg(mbp_min='min', mbp_max='max').reset_index()
    hr = F[['stay_id', 'min_heart_rate', 'max_heart_rate', 'min_resp_rate', 'max_resp_rate']].rename(columns={
        'min_heart_rate': 'heart_rate_min', 'max_heart_rate': 'heart_rate_max',
        'min_resp_rate': 'resp_rate_min', 'max_resp_rate': 'resp_rate_max'})
    repl = ['heart_rate_min', 'heart_rate_max', 'resp_rate_min', 'resp_rate_max', 'mbp_min', 'mbp_max']
    o = oasis_df.drop(columns=repl).merge(hr, on='stay_id', how='left').merge(mb, on='stay_id', how='left')
    def hr_score(a, b):
        if pd.isna(b): return 0
        if b > 125: return 6
        if a < 33: return 4
        if 107 <= b <= 125: return 3
        if 89 <= b <= 106: return 1
        return 0
    def mbp_score(a, b):
        if pd.isna(a): return 0
        if a < 20.65: return 4
        if a < 51: return 3
        if b > 143.44: return 3
        if 51 <= a < 61.33: return 2
        return 0
    def rr_score(a, b):
        if pd.isna(a): return 0
        if a < 6: return 10
        if b > 44: return 9
        if b > 30: return 6
        if b > 22: return 1
        if a < 13: return 1
        return 0
    o['hr_score'] = [hr_score(a, b) for a, b in zip(o['heart_rate_min'], o['heart_rate_max'])]
    o['mbp_score'] = [mbp_score(a, b) for a, b in zip(o['mbp_min'], o['mbp_max'])]
    o['rr_score'] = [rr_score(a, b) for a, b in zip(o['resp_rate_min'], o['resp_rate_max'])]
    comp = ['preiculos_score', 'age_score', 'gcs_score', 'hr_score', 'mbp_score', 'rr_score', 'temp_score',
            'urine_score', 'mechvent_score', 'electivesurgery_score']
    o['oasis'] = o[comp].sum(axis=1); o['oasis_prob'] = 1 / (1 + np.exp(-(-6.1746 + 0.1275 * o['oasis'])))
    return new, o[oasis_df.columns]
new_final, new_oasis = patch(final_df, oasis_df, vc, lc)
assert len(new_final) == len(final_df) and len(new_oasis) == len(oasis_df) and new_final['stay_id'].is_unique
print(f'Mean OASIS {oasis_df.oasis.mean():.2f} -> {new_oasis.oasis.mean():.2f}; changed in {(oasis_df.oasis.values != new_oasis.oasis.values).mean():.1%} of stays')
new_final.to_csv(BASE + 'mortality_modeling_table.csv', index=False); new_oasis.to_csv(BASE + 'oasis_scores.csv', index=False)

# %% [markdown]
# ## D. Check ranges after the fix

# %%
v = [c for c in new_final.columns if c.startswith(('min_', 'max_')) and any(k in c for k in ['dbp', 'sbp', 'heart', 'resp', 'spo2', 'temp'])]
print(new_final[v].describe(percentiles=[.001, .999]).T[['min', '0.1%', '99.9%', 'max']].round(1).to_string())
print('\nDONE. Next: restart Step 12 and run ALL cells, then Step 17.')
