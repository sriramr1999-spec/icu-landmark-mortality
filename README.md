# Code for in-hospital mortality prediction at the 24-hour ICU landmark (MIMIC-IV 3.1)

Anonymous repository for double-blind review. It contains the analysis code only. It contains no MIMIC-IV data. MIMIC-IV must be obtained from PhysioNet (https://doi.org/10.13026/kpb9-mt58) by credentialed users who have signed the data use agreement.

## What is here
| Folder | Content |
|---|---|
| `code/00_cohort_and_features` | First ICU stay per hospital admission, adults, ICU stay of at least 24 h; vital-sign and laboratory aggregation over the first 24 h; the modelling table |
| `code/01_oasis` | First OASIS extraction |
| `code/02_data_fixes` | Corrections applied to the files above, in order (see below) |
| `code/03_analysis` | Patient-level split, models, OASIS comparisons, bootstrap, calibration, thresholds, decision curves, subgroups |
| `code/04_figures` | Figures 2-5 and Supplementary Figures S1-S2 |
| `code/05_revision_analyses` | Revision analyses: within-fold preprocessing, input-set comparisons, equal review capacity, paired net benefit, calibration table (step 19); benchmark against the MIT-LCP reference OASIS (step 20); cohort flow, laboratory availability by storage time and availability-restricted refit (step 21); calibration, fixed-threshold, decision-curve and subgroup results against the reference OASIS (step 22) |
| `results_tables/` | Aggregate result tables (no patient-level data) behind the manuscript tables, produced by steps 19-22 |
| `predictor_definitions.md` | Item IDs, units, summaries and the OASIS-to-input mapping |

## Run order
The scripts were run in one Google Colab session per step, with the MIMIC-IV files in Google Drive. Each folder-level file starts by mounting Drive; edit the path constants (`BASE_PATH`, `BASE`) at the top.

1. `00_cohort_and_features/step1-4_cohort_vitals_labs_table.py` (cohort, vitals, labs, `mortality_modeling_table.csv`)
2. `01_oasis/step7_oasis_initial.py` (needs the objects created in step 1, so run it in the same session)
3. `02_data_fixes/step13_temperature_fix` (Celsius and Fahrenheit temperature items; patches both tables)
4. `02_data_fixes/step14_cohort_flow_and_age_at_admission` (cohort flow counts, death timing, age at admission)
5. `02_data_fixes/step15_landmark_exclusions` (exclude deaths at or before 24 h, deaths without a time stamp, and discharges by 24 h)
6. `02_data_fixes/step16_oasis_official_rules` (Glasgow Coma Scale rule for intubated patients, ventilation window, OASIS rebuild)
7. `02_data_fixes/step18_plausibility_filter` (physiological limits for vitals and labs; rebuilds features and OASIS components)
8. `03_analysis/step12_main_analysis` (all results tables; writes the `revision_*` files)
9. `04_figures/step17_figures` (reads the `revision_*` files)
10. `05_revision_analyses/step19_revision_analyses` (reads the modelling table, `oasis_scores.csv` and `revision_test_predictions.csv`; writes `step19_*` files)
11. `05_revision_analyses/step20_oasis_reference_benchmark` (needs BigQuery access to the PhysioNet `physionet-data.mimiciv_3_1_derived.oasis` table; see below)
12. `05_revision_analyses/step21_lab_availability_cohort_flow` (needs the raw `icustays`, `admissions`, `patients` and `labevents` files; reads the `step19_*` predictions)
13. `05_revision_analyses/step22_reference_threshold_dca_subgroups` (reads the `step19_*` predictions and the reference table saved by step 20; no BigQuery sign-in; writes aggregate `step22_*` files and a figure)
14. `05_revision_analyses/step23_vitals_storetime_audit` (needs the raw `icustays` and `chartevents` files; writes aggregate `step23_*` files)
15. `05_revision_analyses/step24_vitals_labs_availability_refit` (needs raw `icustays`, `chartevents` and `labevents`; reads the modelling table, `step19_*` predictions, `oasis_scores.csv` and the reference table from step 20; refits all four models with laboratory results and vital signs restricted to values stored by the 24-hour landmark and writes aggregate `step24_*` files plus one row-level file, `step24_test_predictions_availability.csv`, which must not be shared; about 1-1.5 hours)

Location note: steps 1-21 are in the folder `2 file/code/`; steps 22-24 are in `code/05_revision_analyses/`. The results of steps 21, 23 and 24 are reported in Supplementary Table S10.

Steps 13 to 18 overwrite the earlier tables and keep backups (`*_before_*.csv`). The final features therefore come from steps 13 and 18, and the final OASIS scores from steps 16 and 18.

## Instructions for a credentialed researcher
1. Obtain MIMIC-IV 3.1 from PhysioNet (credentialed access, signed data use agreement). Put the `hosp` and `icu` folders in your own storage.
2. Edit `BASE` (output folder) at the top of each notebook. Run steps 1-13 in the order above. Fixed seed 42; the patient-level split, bootstrap resamples and models are reproducible with the pinned package versions in `requirements.txt`.
3. Step 20 queries the table `physionet-data.mimiciv_3_1_derived.oasis` in BigQuery. This requires a Google account linked to your PhysioNet profile, with MIMIC-IV BigQuery access approved on PhysioNet, and your own Google Cloud project (set `PROJECT` or the `GCP_PROJECT` environment variable). If the pop-up sign-in fails because the Colab account differs from the PhysioNet-linked account, run the manual sign-in cell. The notebook also clones MIT-LCP/mimic-code and prints the commit and SQL used (commit e3e0310 was used for the manuscript).
4. Step 21 takes 20-40 minutes to read `labevents`; the storage-time check for vital signs is done in steps 23 and 24.
5. Row-level files (`*_test_predictions*.csv`, `oasis_reference_bq.csv`, the modelling table) derive from restricted-access data and are not part of this repository; regenerate them with the steps above.

## Version
`v1.0-review` (December 2026): code snapshot matching the manuscript submitted for review. See `CHANGELOG.md`.

## Known limitations of this package
- The first steps share variables between cells, so they need to be run in one session, not as independent scripts.
- Elective surgery in OASIS is approximated by an elective admission, because the services table was not used.
- Software: Python 3.13, scikit-learn 1.6.1, XGBoost 3.4.1, LightGBM 4.6.0, pandas 2.2.3, NumPy 2.4.6, SciPy 1.16.3, seed 42.

## Licence
MIT.

Note: every notebook sets `BASE` (e.g. `/content/drive/MyDrive/MIMIC_IV_project/outputs/`); edit it to your own folder.
