# Predictor and OASIS definitions

Taken from the Supplementary Tables S1 and S4 of the manuscript. All variables use the window from ICU admission to 24 hours later unless stated.

**Table S1.** Variables, data sources and item identifiers (MIMIC-IV 3.1). Each variable was summarised over the window from ICU admission to 24 h later.

| Variable | Source table | Item IDs | Unit | Summaries |
|---|---|---|---|---|
| Heart rate | icu.chartevents | 220045 | beats/min | min, max, mean, SD |
| Respiratory rate | icu.chartevents | 220210 | breaths/min | min, max, mean, SD |
| Oxygen saturation (SpO2) | icu.chartevents | 220277 | % | min, max, mean, SD |
| Systolic blood pressure | icu.chartevents | 220179 (non-invasive), 220050 (arterial) | mmHg | min, max, mean, SD |
| Diastolic blood pressure | icu.chartevents | 220180 (non-invasive), 220051 (arterial) | mmHg | min, max, mean, SD |
| Temperature | icu.chartevents | 223762 (Celsius), 223761 (Fahrenheit, converted) | degrees C | min, max, mean, SD |
| Creatinine | hosp.labevents | 50912 | mg/dL | min, max, mean |
| Blood urea nitrogen | hosp.labevents | 51006 | mg/dL | min, max, mean |
| Sodium | hosp.labevents | 50983 | mEq/L | min, max, mean |
| Potassium | hosp.labevents | 50971 | mEq/L | min, max, mean |
| Bicarbonate | hosp.labevents | 50882 | mEq/L | min, max, mean |
| White blood cell count | hosp.labevents | 51301 | K/uL | min, max, mean |
| Haemoglobin | hosp.labevents | 51222 | g/dL | min, max, mean |
| Platelets | hosp.labevents | 51265 | K/uL | min, max, mean |
| Glucose | hosp.labevents | 50931 | mg/dL | min, max, mean |
| Lactate | hosp.labevents | 50813 | mmol/L | min, max, mean |
| Age, sex, admission type | hosp.patients, hosp.admissions | - | years | age at admission; sex; 9 one-hot categories |
| OASIS: Glasgow Coma Scale | icu.chartevents | 220739 (eye), 223900 (verbal), 223901 (motor) | points | lowest total in window |
| OASIS: mean arterial pressure | icu.chartevents | 220052, 220181, 225312 | mmHg | min, max |
| OASIS: urine output | icu.outputevents | 226559, 226560, 226561, 226584, 226563, 226564, 226565, 226557, 226558, 226567 | mL | sum over window |
| OASIS: invasive ventilation | icu.procedureevents | 225792 | - | any episode overlapping window |
| OASIS: pre-ICU length of stay | hosp.admissions | - | minutes | minutes from admission to ICU admission |

**Table S4.** Mapping of the ten OASIS components to model inputs and score bins. Timing: ICU admission to 24 h later unless stated. A missing component scores 0 points in OASIS; in the models, missing raw inputs were median-imputed.

| OASIS component | Raw model input(s) | Points by bin |
|---|---|---|
| Pre-ICU length of stay | preiculos (minutes from hospital admission to ICU admission) | <10.2: 5; 10.2 to <297: 3; 297 to <1,440: 0; 1,440 to <18,708: 2; >=18,708: 1 |
| Age | age at admission (years) | <24: 0; 24-53: 3; 54-77: 6; 78-89: 9; >=90: 7 |
| Glasgow Coma Scale | gcs_min (lowest total; intubated patients scored by the official verbal rule) | <=7: 10; 8-13: 4; 14: 3; 15: 0 |
| Heart rate | heart_rate_min, heart_rate_max | max >125: 6; min <33: 4; max 107-125: 3; max 89-106: 1; else 0 |
| Mean arterial pressure | mbp_min, mbp_max | min <20.65: 4; min <51: 3; max >143.44: 3; min 51 to <61.33: 2; else 0 |
| Respiratory rate | resp_rate_min, resp_rate_max | min <6: 10; max >44: 9; max >30: 6; max >22: 1; min <13: 1; else 0 |
| Temperature | temperature_min, temperature_max | max >39.88: 6; 33.22-35.93: 4; min <33.22: 3; min >35.93 to 36.39: 2; max 36.89-39.88: 2; else 0 |
| Urine output | urineoutput (mL, sum over window) | <671: 10; 671-1,427: 5; 1,427-2,544: 1; >6,897: 8; else 0 |
| Invasive ventilation | mechvent (0 or 1; any episode overlapping the window) | yes: 9 |
| Elective surgery | electivesurgery (0 or 1; approximated by elective admission type) | not elective: 6 |
