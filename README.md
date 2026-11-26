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

Steps 13 to 18 overwrite the earlier tables and keep backups (`*_before_*.csv`). The final features therefore come from steps 13 and 18, and the final OASIS scores from steps 16 and 18.

## Known limitations of this package
- The first steps share variables between cells, so they need to be run in one session, not as independent scripts.
- Elective surgery in OASIS is approximated by an elective admission, because the services table was not used.
- Software: Python 3.13, scikit-learn 1.6.1, XGBoost 3.4.1, LightGBM 4.6.0, pandas 2.2.3, NumPy 2.4.6, SciPy 1.16.3, seed 42.

## Licence
MIT.
