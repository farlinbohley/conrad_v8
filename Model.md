# Conrad Field V8.1

## What this prototype can establish

The device logs temperature, pH and specific conductance at 25 °C (EC25) automatically. A U.S. research mode estimates which **freshwater stream visits** might merit extra follow-up. The target is whether a separately reported E. coli result was **strictly above 235 per 100 mL**. A result of exactly 235 is below or equal. This research cutoff draws on one [EPA recreational reference](https://www.epa.gov/sites/default/files/2015-10/documents/rwqc2012.pdf#page=50). The relevant local program sets its own rules. This device cannot measure E. coli, detect pathogens, certify drinking water or establish swimming safety.

The primary use to investigate is an automatic field log alongside an existing program. Continue scheduled independent tests. Use the default **readings-only** profile at unvalidated locations and for any trial where staff should stay blinded. No study in this package was a prospective partner trial or a physical test of the proposed hardware.

- [Run the historical demo](../Conrad%20V8.html) for 4,603 recorded visits, including mistakes.
- [Run a regional comparison](Regional.html) for the independent Virginia sample or seven recurring Lao sites.
- [View the market analysis](Markets.html) or [build the prototype](Guide.html).
- See [sources](SOURCES.md) for the original programs, hardware and reuse notices. Paths below point to the full project.

## Which result matters?

**For a field prototype**, use the comparison with no rain data below. **To check the improvement over V7**, use the same archived measurements for both versions. **For a new market**, compare a simple site-history rule and the proposed extra measurements on later local visits under the same workload. These have different inputs and denominators.

### Matched comparison with V7

The first two studies use complete prior rain and original archive precision. They include some EC values beyond the proposed probe’s range. The operating point is the standard cutoff. Each comparison uses identical station-days and the same event definition.

| Group | Scored | Method | Caught | Missed | False alerts | Accuracy | Recall | Precision |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| V7 archive | 1,659 | V7 | 593 | 101 | 386 | 70.6% | 85.4% | 60.6% |
| V7 archive | 1,659 | V8, site history or coordinates | 595 | 99 | 336 | 73.8% | 85.7% | 63.9% |
| New watersheds A | 673 | V7 | 132 | 53 | 241 | 56.3% | 71.4% | 35.4% |
| New watersheds A | 673 | V8, coordinates | 145 | 40 | 236 | 59.0% | 78.4% | 38.1% |

The archive is a previously examined benchmark. The new system can use additional historical station context. Its accuracy improved by 3.1 percentage points (95% paired watershed bootstrap interval +0.9 to +6.0). A is the preselected transfer comparison in the base release. The 2.7-point accuracy gain there is uncertain (−2.5 to +7.5 points), as is the 7.0-point recall gain (−0.8 to +14.6). This first comparison on A precedes the addition of its pre-2025 profiles to the device. See [base metrics](results/metrics.csv), [paired intervals](results/paired_intervals.csv) and [the original plan](results/release.json).

### What the offline kit would have shown

Use the combination probe with a confirmed exact station when available, coordinates otherwise. Apply the raw input limits and then round to 0.1 °C, 0.01 pH, 0.1 µS/cm and five decimal places for coordinates. Check limits again. Use **no rain data**. Include both Flagged and Review band. Unscored records remain separate.

| Group | Scored / all | Caught / elevated scored | Missed | False alerts | Recall | Unscored elevated |
|---|---:|---:|---:|---:|---:|---:|
| Archive | 1,557 / 1,681 | 579 / 646 | 67 | 441 | 89.6% | 53 |
| A | 647 / 674 | 147 / 176 | 29 | 209 | 83.5% | 9 |
| B | 545 / 583 | 106 / 135 | 29 | 130 | 78.5% | 14 |
| James River new stations | 1,662 / 1,665 | 172 / 270 | 98 | 468 | 63.7% | 1 |
| Rivanna subset of James | 118 / 118 | 11 / 20 | 9 | 28 | 55.0% | 0 |

B came from a separate group of 110 stations in 67 basins across 13 states. Its 545 scored visits cover 109 stations in 66 basins. Of these, 436 had usable prior profiles. With the standard cutoff alone, 197 visits were flagged, 93 elevated results were caught, 42 were missed and 104 were false alerts. Including Review adds 39 visits, 13 additional catches and 26 extra false positives. The 95% watershed interval for recall with review is **64.5%–88.7%**. When all 149 elevated records in B are counted, including 14 with no usable reading, the kit caught only 106/149 (71.1%). A missing result must remain visible.

B’s original preselected weather study used 573 complete matched visits at source precision. With confirmed profiles or coordinates it caught 108/143 with standard flags, or 113/143 including Review. It does not determine the in-range, offline results above. See [frozen review method](results/review.json), [weather study](results/review_results.csv), [coverage](results/field_coverage.csv), [device metrics](results/field_budget.csv) and [intervals](results/offline_intervals.csv).

### What a higher budget changes

All rows below use the same 545 eligible visits in B with 135 elevated reports, no weather and review included. Each probe has its own model. For unknown sites the three-reading setup uses coordinates and reduced models omit location. The extra station models for reduced probe sets were developed **after** seeing B. Their comparison is retrospective. Simulated register precision does not reproduce sensor error, drift, calibration, interference or motion.

| Automatic readings | Accuracy | Recall | Precision | Missed | False alerts | Follow-ups |
|---|---:|---:|---:|---:|---:|---:|
| Temperature | 64.0% | 88.9% | 39.9% | 15 | 181 | 301 |
| pH + temperature | 66.8% | 87.4% | 41.8% | 17 | 164 | 282 |
| EC25 + temperature | 67.7% | 78.5% | 41.9% | 29 | 147 | 253 |
| All three | 70.8% | 78.5% | 44.9% | 29 | 130 | 236 |

Buy the combination probe if you want all three measurements, the full regional comparison, and fewer false alerts on B. At the cheaper pH option, 12 fewer elevated visits were missed on B but 34 additional false alerts were triggered. In Rivanna the pH option caught 15 of 20 with 39 false alerts versus the combo’s 11 with 28. These tradeoffs differ by site. The prices in the [shopping tool](Taobao.html) are for complete prototypes before shipping and assembly, based on external reference prices and accessory allowances.

A separate optical experiment on 771 matched visits found that adding archival turbidity in FNU increased recall from 70.7% to 77.8% without rain. With rain it improved recall but reduced accuracy slightly. The eligible selection was different, and a cheap optical sensor does not automatically measure comparable FNU. This channel stays outside the firmware. See [optical experiment](results/optics_summary.csv).

### Are the extra readings worth ¥270?

At the normal cutoff, a model can catch more elevated results simply by asking for more follow-ups. The [comparison in the shopping checklist](Taobao.html#compare) lets you hold the workload fixed. Each entry below is a count of elevated results caught, with exactly the same slots and visits across the four options in that row. Every build measures temperature. The pH and EC columns each add one channel. The last column uses both.

| Study and population | Eligible | Elevated | Slots | Temp | + pH | + EC | All three |
|---|---:|---:|---:|---:|---:|---:|---:|
| Device · 13 states, B | 545 | 135 | 181 | 94 | 94 | 90 | 90 |
| Device · James River | 1,662 | 270 | 554 | 139 | 149 | 151 | 157 |
| Device · additional Virginia group | 2,027 | 488 | 675 | 232 | 226 | 199 | 222 |
| Device · four U.S. networks | 1,503 | 566 | 500 | 185 | 202 | 180 | 222 |
| Local · returning Virginia sites | 1,426 | 304 | 475 | 165 | 177 | 180 | 187 |
| Local · returning sites in four networks | 897 | 348 | 298 | 194 | 193 | 194 | 192 |
| Local · seven returning Lao sites | 762 | 492 | 254 | 247 | 248 | 248 | 248 |
| Local · hold out each U.S. watershed | 1,320 | 449 | 439 | 161 | 159 | 163 | 167 |
| Local · hold out each Lao station | 762 | 492 | 254 | 172 | 174 | 153 | 154 |

**Buying decision.** The combination probe lets a team log all three channels and evaluate whether conductivity adds value locally. It is the only single-probe option here that supports the full regional workflow. A pH and temperature kit costs about ¥270 less in reference parts. There is no consistent increase in catches from the extra expense. At the seven returning Lao sites even temperature alone caught 247, compared with 247 for season and site history alone.

**Device rows.** Rank the unadjusted V8 score without rainfall, using the saved profile when present. At unfamiliar U.S. stations the full kit uses coordinates, while the reduced models omit them. All 1,503 in-range visits in the four additional networks lacked a saved profile. The combination’s 20 extra catches versus pH alone amounted to +4.0 per 100 slots (95% interval +0.2 to +9.0). Using the three readings without coordinates caught 209, reducing the difference to +1.4 per 100 (−2.6 to +4.3). This comparison cannot attribute the original gain to EC alone. In the additional Virginia group the difference with coordinates was −0.6 per 100 (−5.3 to +3.8). These comparisons include visits without sufficient local history for the next study.

**Local rows.** Fit each regional model to the same earlier data after removing the unavailable channels. Preserve the seasonal terms, centering, shrinkage, time weights and eligibility requirements from the regional studies below. Use earlier records from the same station for the returning-site comparison. For the last two rows, withhold the entire target watershed or Lao station at training time. On returning Virginia sites the full set gained 2.1 per 100 slots over pH alone (−0.4 to +5.1). These local fits are separate research models. The device runs in readings-only mode outside the U.S.

This is an exploratory analysis on previously examined data. Rank the complete set of later visits, allow one follow-up per three visits rounded down within each network, and divide tied slots evenly. The intervals resample 5,000 sets of entire watersheds, or stations for James and Laos, keeping predictions fixed. The intervals omit retraining uncertainty and adjustments for multiple comparisons. Rows reuse visits across experiments. Do not add them together. See the [ranking results](results/prices_rank.csv), [device cutoffs](results/prices_flags.csv) and [paired comparisons](results/prices_paired.csv). A historical rank requires knowing the other visits, so it cannot set a live cutoff.

## Can the model cross regions?

### A workload comparison fixed in advance

A later check reserved 209 additional Virginia station IDs across 26 watersheds. These were previously unused station IDs in familiar basins. It used only counts reported in CFU/100 mL and only eligible historical measurements from the same reporting unit. The [selection](results/reserve_plan.json) and [method](results/reserve_methods.json) were saved before obtaining the test measurements. These are local files with checksums. No external registration or regulatory validation took place.

Of 2,104 later visits in 2025–26, 77 were out of range and 601 lacked enough history. There were 190 elevated reports in those excluded visits. The remaining 1,426 visits at 142 sites in 24 watersheds contained 304 elevated reports.

The principal question was how many elevated results a team could reach with the same number of follow-ups. Rank all visits retrospectively, give each method one third of the eligible visits rounded down, and split any ties at the last slot equally. Fractional values are expected counts from tied rankings. This is a ranking comparison and requires the full set of visits, so it cannot define a live decision rule.

| Data group | Visits | Slots | Earlier site rate | Add season | Add three readings | V8 with local profiles | 50/50 blend |
|---|---:|---:|---:|---:|---:|---:|---:|
| New Virginia group | 1,426 | 475 | 146.5 | 163 | 187 | 189 | 199 |
| James, CFU only | 1,319 | 439 | 101.3 | 110 | 126 | 136 | 131 |
| Four other Virginia watersheds, CFU only | 931 | 310 | 104 | 108 | 136 | 144 | 149 |
| Seven Lao stations | 762 | 254 | 243.9 | 247 | 248 | — | — |

The last three rows are exploratory. The U.S. profiles in this comparison are regenerated from the same unit-specific historical subset, which differs from the shipped directory. The new group’s local method gained **8.5 elevated results per 100 slots** over history (95% paired interval +2.9 to +14.1) and 5.1 over history plus season (+1.0 to +10.0). It still missed 117 elevated results. With a separate limit per calendar month the local model caught 176 compared with 140.3 for history. The blend gained only 2.1 per 100 over V8 (−0.8 to +4.7) and lost ground on James. It stays outside the firmware. See [workload tables](results/capacity_summary.csv), [paired intervals](results/capacity_paired.csv), [inclusion counts](results/capacity_coverage.csv) and [ordinary threshold results](results/capacity_fixed.csv).

The [regional tool](Regional.html) replays the three local approaches using fixed earlier history by default. Select Virginia and 2025 or Laos and 2018. The first table uses the selected cutoff. The second table compares the same number of follow-ups, independently of the first cutoff. In Virginia at 0.50, the local three-reading model had 80.6% accuracy but caught only 75/304 elevated visits. Accuracy alone can be a misleading sales claim.

### Test an area with no prior observations

Can history from nearby watersheds substitute for a new station’s own records? We reserved 96 previously unused station IDs from each of four U.S. networks, rotating across watersheds in a deterministic order. We excluded IDs already used in the earlier studies and earlier site-specific requests. Providers had reported usable MPN records in the project. The [selection](results/agency_plan.json) preceded the historical downloads and the [analysis rules](results/agency_methods.json) were fixed before the later downloads. These are checksummed local records. The networks and some basins were familiar. The new test concerns unused stations within these networks.

The source queries yielded 6,473 earlier station-days in 2013–24 and 1,577 later station-days at 291 sites in 2025–26. We used MPN/100 mL only. Of the later records, 317 had a common activity ID and 1,260 depended on an exact timestamp. The register simulation and range checks excluded 74 later visits, and 183 more in Indiana lacked enough earlier data from other watersheds. The combined exclusions contained 135 of 584 elevated reports. Of the retained 1,320 visits at 270 sites in 85 watersheds, 449 were elevated.

For each eight-digit watershed, exclude every earlier visit in that watershed. Refit only on the same agency’s other watersheds, requiring at least 30 earlier in-range visits, three sites and two other watersheds. Use a shared intercept and the weighted agency center from that fit, with the same seasonal harmonics, sensor transformations, shrinkage and time weighting as the local study. The main comparison adds sensors to the seasonal model. Neither fit uses coordinates, local hour or rainfall. Give each method one follow-up per three eligible visits within each agency, rounding down and sharing ties.

| One reporting network per state | Scored / all | Elevated scored | Slots | Season caught | Season + sensors caught | Sensor model missed |
|---|---:|---:|---:|---:|---:|---:|
| Arizona | 233 / 263 | 33 | 77 | 16 | 15 | 18 |
| Florida | 487 / 520 | 127 | 162 | 42 | 39 | 88 |
| Indiana | 345 / 539 | 164 | 115 | 69.25 | 61 | 103 |
| Minnesota | 255 / 255 | 125 | 85 | 40 | 52 | 73 |
| Combined | 1,320 / 1,577 | 449 | 439 | 167.25 | 167 | 282 |

**There was no clear gain in a new watershed.** The sensor model caught 0.06 fewer elevated results per 100 follow-ups than season alone (95% interval −5.4 to +3.3). The 5,000 paired resamples use whole watersheds within each agency with fixed predictions. Intervals exclude retraining uncertainty. A pooled ranking across held-out areas can be affected by different training baselines. In a second, exploratory check, with separate budgets by watershed, sensors caught 161 versus about 168 for season alone in 414 available follow-ups. Comparing four individual networks creates additional opportunities for a chance finding. No network here represents an entire state.

On the 1,320 visits, V8 with coordinates caught 185 in 439 slots. Running its normal no-weather rule including review would instead flag 1,082, catching 417 with 665 false alerts. The shipped model may have trained in some of these watersheds. Its comparison with the stricter held-out local fits does not isolate a geographic effect.

A different subset of **897 returning visits** at 89 stations had enough earlier MPN reports at the exact site. In 298 slots, earlier station history caught about 185.5 of 348 elevated visits. Adding season caught 196. Using season plus sensors caught 192 (gain over history +2.2 per 100 slots, interval −2.7 to +8.2). The U.S. model with reconstructed station profiles caught 199, compared with 139 using its coordinates alone. The experimental profiles are absent from the device. Another 680 later visits, including 236 elevated results, did not qualify for this comparison.

In an exploratory check at the seven Lao stations, hold each station out in turn instead of a watershed. In 254 slots on 762 later visits, season alone caught 171 and season plus sensors caught 154. The corresponding returning-site comparison caught 247 and 248. These sites can be connected, and those data informed earlier analyses. They illustrate the importance of local station history without validating a new market.

Run the [new-location comparison](Regional.html#transfer) using a supplied network or an eight-column local file. Give all sites in a shared catchment the same area code. The browser withholds each target area’s earlier data from its own fit. The first row shares a single budget, the second limits follow-ups separately by area, and the third uses the recurring-site fit on a potentially different subset. The supplied U.S. CSVs include in-range visits only. The panel also shows the excluded counts from the original files. See [coverage](results/agency_coverage.csv), [workload](results/agency_ranking.csv), [paired differences](results/agency_paired.csv), [thresholds](results/agency_fixed.csv) and [separate area budgets](results/agency_within.csv).

### Southeast Asia

- **Direct transfer failed in Laos.** The U.S. three-reading model without coordinates or rain at the standard cutoff caught 364 of 889 elevated results in 1,305 station-days at 33 sites (40.9% recall, AUROC 0.511). It used recorded local clock times. Matching EC compensation and measurement protocols remain unverified. This is a stress test on published data, not evidence about population prevalence.
- **Earlier local results helped.** On 762 later visits at seven recurring sites in 2018–21, with 492 elevated results, direct U.S. transfer caught 207. An experimental U.S. fit through 2017 with annual updates from earlier local records caught 445. A simpler annually refreshed site rate caught 469 with 173 false flags, triggering 642 follow-ups. See [Lao comparisons](results/lao_summary.csv) and [history experiments](results/history_transfer.csv).
- **The sensors’ incremental benefit is uncertain.** In the separate fixed-history workload study the gain over site history was 1.6 per 100 slots (95% site interval −0.8 to +11.3, only seven sites). In the local tool’s ordinary 0.50 cutoff study, a fixed historical rate caught 478, and the combined model caught 477 with 44 more false positives. A changing history policy explains why those figures differ from 469 and 445.
- **Vietnam and the Philippines** have no equivalent verified test in this package. Treat them as potential markets for interviews. Hong Kong river data provide an additional East Asian sensitivity check, with uncertain EC comparability and no complete clock-time field. The Hong Kong local fit cannot validate Southeast Asia. See [local study](results/local_summary.csv) and [source notes](SOURCES.md).

### Why changing a cutoff needs its own trial

An alternative learned thresholds from earlier James River records separately for locations with and without a profile. For the Rivanna subset this caught 18/20 elevated results but triggered 44 false alerts. We then locked it before a further 1,512-record Virginia evaluation at different stations. On 1,506 eligible visits, including 407 elevated visits, the shipped rule with review caught 296 with 486 false alerts. Applying the James cutoffs caught 346 with 708 false alerts. That is **50 additional catches at the cost of 222 extra false alerts**. The experimental threshold and those extra stations are absent from the device. See [threshold plan](results/adaptation.json) and [results](results/adapt_summary.csv).

### Run a silent pilot

The [pilot log](Pilot.html) checks a planned register against overlapping USB backups from one device and build. Its example takes the same 118 public Rivanna visits, simulates four overlapping files at register precision and recovers 118 distinct visits from 126 rows. The dates, times and measurements come from public records. The device tags, sequence numbers and exports are simulated. No partner field trial took place.

Keep a dated schedule before reviewing results. Include missed visits. Keep each device, reset history, region, probe setup and reporting method separate. Resolve repeated saves using an agreed rule. The time draft proposes a timestamp only for an unlabeled row with one possible log. Confirm times against independent visit IDs. The analyst must check each match. Matching the clock alone cannot prove the two readings refer to the same visit.

The default report counts log coverage, missing reports and measured changes in entry time. It exports matched three-sensor records for the regional analysis. Earlier history remains necessary. The optional U.S. research comparison applies the shipped no-weather models to matched visits with an independent result and a confirmed location after the study. Evaluate both cutoffs, report missing outcomes and compare against the partner's earlier history and workload. A starting proposal of 72 planned visits tests feasibility only. Even a high observed recall on a few elevated results cannot validate a market.

## How the software works

### Data and leakage controls

1. The development pool has 40,294 unique U.S. station-days, 1,587 station IDs and 324 eight-digit hydrologic units. It combines 19,038 original rows, 992 earlier records from project archives and 20,264 additional public records. The latest allowed training day is 17 December 2024. Each model uses the applicable subset shown below. We use the 2025–26 data only for evaluation. Earlier versions of the archive informed project design.
2. New Water Quality Portal extracts retain accepted, final, validated or historical actual records with appropriate units. Exclude censored values, qualifiers and incomplete matches. Prefer the same activity. Where the provider separates field and lab records, require the identical site, local date, time and time zone with one qualifying field activity. Keep one observation per site-day by a deterministic rule. B includes 160 same-activity and 423 time-matched visits. All the new Virginia follow-ups depend on exact time matches across activity IDs. That pairing is weaker than a common sample ID.
3. CFU and MPN are different measurement methods. The U.S. base analysis uses the common numeric threshold on both as reported, without conversion. Method changes, sampling selection, missing storm visits, repeat sites, reporting lags, EC correction conventions and temperature units can all affect transfer. The new Virginia comparison separately restricted training history and evaluation to CFU. Records provide no estimate of a national rate or market size.
4. During development, predict 2019–20, 2021–22 and 2023–24 from earlier years. Evaluate both chronological splits and four grouped folds per window with the validation watersheds absent from model fitting. An exact-site model may still use that site's **own pre-window history**. This is a different question from having no prior local records. Development gives 70% weight to grouped folds and 30% to chronological folds. The objective mixes overall ranking, performance at several recall levels and within-watershed ranking, with a complexity penalty.
5. The original A evaluation with coordinates excludes its basins from both U.S. development sources. Later we added only historical A profiles. B excludes the development basins, A and the archived basins. The James and other Virginia follow-ups are new **station IDs in familiar catchments**. Different IDs or hydrologic codes cannot guarantee complete hydrologic independence. Multiple exploratory analyses limit statistical generalization.
6. Exact-site profiles draw on up to twelve previous years through December 17 of the preceding year, with at least three earlier retained station-days. They include weighted local frequencies and levels, typical sensor values, variability, number and age of visits, and seasonal summaries around the current month. Weighted frequencies have a six-year half-life. Seasonal summaries use the current month and its two neighbors, smoothed toward site-wide summaries. Device profiles are frozen for 2025 onward. There is no in-field training or remote model update.

### Models and thresholds

The base estimators are XGBoost classification and log-count regression trees. Classifier outputs and transformed regression scores are combined with weights chosen on pre-2025 folds. The regression component uses the standard normal CDF at (predicted log10(1 + count) − log10(236)) / 0.5. Use the outputs as **research scores**. Calibration as probabilities has not been established. The compact station estimators in V8.1 use a fixed equal mixture of a small 150-round classifier and regressor.

Time features are local hour and a sine/cosine pair for day of year. Conductivity uses log(1 + EC25). Optional rain totals include prior 1, 2, 3 and 7 complete days, differences and a weighted total, transformed after differencing. New station-day weather uses a complete prior week from the nearest available of up to ten nearby gauges within 50 km. Missing rain selects a separately fitted model. A real zero is different from unknown weather. The suffixes dry and wet in the code mean **rain data absent and present**, independent of whether rain fell.

The standard operating point aimed for at least 80% recall on both development designs. The lower threshold aimed for 85%. Those goals were set before deployment and do not guarantee recall on other data. Scores at or above the standard cutoff count as Flagged. The Review band spans the lower threshold up to the standard cutoff. Below cutoff never means safe.

| Input profile | Without rain, training rows | Standard / review | With rain, training rows | Standard / review |
|---|---:|---|---:|---|
| Temperature | 19,618 | .241 / .217 | 37,868 | .289 / .264 |
| pH + temperature | 19,618 | .256 / .226 | 37,868 | .290 / .260 |
| EC25 + temperature | 19,618 | .261 / .230 | 37,868 | .282 / .259 |
| All three, no location | 19,618 | .283 / .244 | 37,868 | .302 / .265 |
| All three, coordinates | 39,882 | .261 / .213 | 37,868 | .272 / .222 |
| All three, exact site | 32,554 | .289 / .229 | 31,120 | .294 / .240 |
| Temperature, exact site | 32,554 | .273 / .228 | 31,120 | .285 / .236 |
| pH + temperature, exact site | 32,554 | .277 / .229 | 31,120 | .299 / .253 |
| EC25 + temperature, exact site | 32,554 | .269 / .228 | 31,120 | .308 / .250 |

See the [frozen core](results/release.json), [review thresholds](results/review.json), [smaller station models](results/compact/lock.json) and [lookup table](data/firmware_sites.csv). The 911 station codes cover 607 original USGS profiles and 57, 109 and 138 additions for A, B and James respectively. Do not substitute a nearby site. Directory membership demonstrates data availability only.

### Regional tool

The local study uses a weighted historical rate, a logistic model adding two pairs of seasonal sine and cosine terms, and one that also adds site-centered temperature, pH and log EC. It fits a separate intercept per station with shared regularized slopes in that regional file. A half positive and half negative pseudo-observation moderate small-sample values. Each fit uses only earlier labels. Slopes start over region by region. The default keeps everything fixed at the split. Annual refresh uses earlier years only if you explicitly select it. No U.S. geography or local clock time is required. [Protocol](regional/protocol.json) and [frozen analysis](regional/audit.js).

The exercise needs an independent series from the actual partner, a stable lab method, an explicit split date and repeat sites. Three earlier visits is the technical minimum to include a station. It is far too little to establish transfer. Plan separate untouched sites and seasons before any operational trial. Record skipped visits, compare the historical rule at equal workload, and check each site, quarter and visit type. For the U.S. device a new watershed can be scored only experimentally. For Southeast Asia, stay in readings-only mode. Require separate local validation and review before considering changes.

### Instrument sensitivity and verification

The combination probe’s demonstration guard checks eight extreme combinations of ±0.5 °C, ±0.15 pH and ±20 µS/cm. On 534 B visits with complete weather and enough distance to measurement limits, 106 standard no-rain decisions changed at one or more corners. This **stress test** cannot estimate an error rate. The device also warns about the review boundary. Interior changes, interference and systematic bias can still occur. See [sensitivity counts](results/meter_switches.csv).

For the delivered build, the [software parity check](results/parity.json) evaluated 76,690 eligible model/record combinations across all 18 profiles, including twelve artificial calendar cases. Native desktop C++ and JavaScript made the same standard and review decisions as the Python reference. This includes raw model checks separate from field range rejection. Additional tests evaluate the final application, simulated serial responses and rounded device comparisons. The desktop test runner cannot verify the ESP32 board’s physical I/O, floating-point library, power, timing, waterproofing or actual measurement accuracy.

Intervals in these notes resample entire basins or, for specific analyses, stations. They describe variation under those clusters and this record selection. They do not address every dependence, data shift, model choice or measurement error. Preserve all scheduled independent checks and consult the monitoring program’s local rules.
