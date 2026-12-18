# Conrad Field V8.1

An offline research prototype for freshwater stream monitoring. A touchscreen automatically reads water temperature, pH and conductivity corrected to 25 °C from a compatible probe. It can record visits anywhere within the instrument’s limits. Optional U.S. research models estimate which visits may merit extra follow-up.

**The probe does not measure E. coli or establish drinking or swimming safety.** The research target is a separate reported E. coli result strictly above 235 per 100 mL. Keep scheduled independent testing, qualified supervision and local reporting unchanged. Use clean tap water for the classroom demonstration. The proposed board and probe have not been physically tested together.

## Start here

### From GitHub

Clone into a fresh folder named `conrad_v8`. If you use **Download ZIP**, extract it and rename `conrad_v8-main` to `conrad_v8`. The offline pages use this folder name for their links.

From inside `conrad_v8`, run these commands with Python 3.10 or later. They use only the standard library.

```sh
python3 prototype/app.py
python3 verify.py --field
```

The first command writes or replaces `Conrad V8.html` **one level above** the repository. Open it in a browser and keep it next to the `conrad_v8` folder.

The public checkout includes the processed data, saved models and source manifests. It omits raw Water Quality Portal ZIP files because some station descriptions contain personal contact details. The full research verification, study replay and release packaging require original downloads matching the hashes in the manifests. Use `--field` for offline checks on a fresh clone.

### From a Field or Project release archive

Extract the **whole ZIP** to a folder. Keep the folder structure and open [Conrad V8.html](../Conrad%20V8.html) in a modern browser. The research demo, installer, results and logs work locally. External shops, references and downloads from third parties require internet access. No account is needed for the local pages.

| Goal | Open | First action |
|---|---|---|
| Show the model before buying | [Interactive demo](../Conrad%20V8.html) | Reveal the lab result for each of the first four visits. They include a false alert and a miss. |
| Choose a sensor budget | [Compare kits by region](Taobao.html#compare) | Switch between fixed numbers of follow-ups and the usual U.S. flag rules. Try the four U.S. networks and then the local Lao study. |
| Buy online in Shenzhen | [Taobao checklist](Taobao.html) · [中文采购与接线图](output/pdf/Shenzhen.pdf) | Confirm the K=1 probe, board suffix, register map, low-load power and delivery date. Use the copyable Chinese seller messages. |
| Assemble a device | [Build guide](Guide.html) | Review the wiring, calibration checks and six-step checklist with a teacher or technician. |
| Install or export | [USB tool](USB.html) | Connect only the correct display by USB at a dry desk. Check the printed model and flash before installing. |
| Choose a market | [Pilot brief and calculator](Markets.html) · [7-page PDF](output/pdf/Markets.pdf) | Start with one U.S. monitoring team. Treat Laos as a research test and Vietnam as a customer interview lead. |
| Track a pilot | [Visit schedule and log](Pilot.html) | Try the 118-visit historical example. Combine overlapping backups from one device and check lost visits. |
| Test another region | [Regional comparison](Regional.html) | Try Virginia and Laos for returning sites. For a new watershed, try the four U.S. networks or upload a partner’s historical file with area codes. |
| Explain the numbers | [Model evidence](Model.html) · [Sources](Sources.html) | Check which visits, sensor settings, workloads, thresholds and exclusions apply. |

**Recommended kit** — Waveshare ESP32-S3-Touch-LCD-4.3B-BOX 28141 and Renke RS-PHEC5-N01-3, K=1, water version, RS485 Modbus RTU. Budget ¥991–1,191 before freight and assembly. This includes a planning allowance for a protected regulated 12 V DC supply, fused harness, connectors, dry box, tools and check supplies. Prices are external references and estimates. Taobao variant, stock, shipping and Shenzhen arrival require seller confirmation. No orders have been placed.

**First power-up** — Use the USB guide with a new 4.3B display, all external wiring and DC power disconnected. Installation replaces the board’s firmware and partition table. Back up existing data first. Replay all ten archived cases and run the USB replay check. Power down and disconnect USB. Have a qualified adult verify the unpowered harness and polarity against the actual manuals. Use the approved low-voltage DC supply by itself for operation. Keep all electronics and connections dry. Check every measurement against an independent reference before relying on the log.

**In use** — The board runs without a phone or internet after programming. Select the probe, set the local clock and verify it at each start. There is no GPS or automatic rain download. A confirmed U.S. station code or coordinates and complete prior rainfall are optional. Missing rain selects a separate model. Never use nearby station IDs or manufacture zero totals. Use the default readings-only mode with a numeric Local tag for a blind pilot or outside the U.S. The device retains **32 saves**. Export after every session. Check the original CSV, keep leading zeros and store a separate folder for each board and reset history.

**At a new partner** — Agree on the sites, method, scheduled visits and follow-up capacity before looking at the results. Keep a record of every failed visit. Work with one consistent lab method and independent reports. Preserve exact times and verify the same visit ID. The pilot log helps reconcile files. Use the seven-column comparison for sites with earlier history. Use the eight-column comparison to withhold a whole watershed and learn from earlier visits elsewhere in that network. Both return retrospective summaries. Neither installs an international scoring rule.

### Evidence in one minute

- On 1,659 matched archived U.S. visits with prior weather, the V7 comparison caught 593 elevated results with 386 false alerts. V8 caught 595 with 336 false alerts. Accuracy changed from 70.6% to 73.8%.
- In the separate U.S. watershed group B, a simulated no-weather combo with review caught 106 of 135 elevated results among 545 scored visits. Another 38 visits were excluded, including 14 elevated results. The 118-visit Rivanna subgroup of the later James study had 11 catches out of 20 elevated results.
- A separate, preplanned retrospective comparison in Virginia allowed 475 follow-ups on 1,426 eligible visits. A locally fitted model caught 187 elevated results. Earlier site history alone caught an expected 146.5 with ties split equally. The full group had 2,104 later visits. This analysis cannot set a future threshold.
- For a new station, try [the other-watershed experiment](Regional.html#transfer). In 439 follow-ups on 1,320 later visits from four U.S. agencies, season plus sensors caught 167 elevated visits. Season alone caught 167.25 with ties shared. Results differed by agency. Confirm performance locally before proposing any workflow change.
- Direct U.S. transfer on Lao records caught only 364 of 889 elevated visits. On seven recurring Lao stations the local model had little demonstrated advantage over history at equal workload. There are no verified Vietnam or Philippines results. No partner pilot has taken place.

## What's included

The **Field** archive has the offline pages, both PDFs, the complete Arduino sketch, firmware images, offline installer, station directory, reference tables, example data, licenses, checks and native smoke tests. The **Project** archive also has the analysis code, processed data snapshots, selected public source downloads, saved models, browser generators and extended tests. Prior Conrad versions are unchanged.

Both archives include CHECKSUMS.sha256. From inside the extracted top folder on macOS, run the following optional check.

```sh
shasum -a 256 -c CHECKSUMS.sha256
```

All further commands assume the working directory is the extracted **conrad_v8** folder. Use an unchanged copy to check the supplied checksums. Use another copy for edits and repackaging. Checksums detect differences from the provided files. They are not a signature or an independent registration of the analysis.

### Optional software checks for either edition

Python 3.10 or later can verify the field package using the standard library. Host tests additionally require a C++17 compiler and Node.js. The tests do not access serial ports.

```sh
python3 verify.py --field
python3 tests/native.py --sanitize
node tests/field.cjs
node tests/merge.cjs
```

Omit `--sanitize` if address and undefined-behavior sanitizers are unavailable. The desktop controller tests include the actual sketch against a simulated board. A successful test cannot verify physical LCD timing, probe calibration, power demand, water resistance, light, drift, or deployment conditions.

### Optional firmware rebuild for either edition

The ready-to-use installer includes the four images. To compile from source, use Arduino CLI 1.6.0 with the [official Arduino-ESP32 package](https://github.com/espressif/arduino-esp32/releases/tag/3.3.7). The only Arduino libraries used are supplied by the core. With the CLI on the executable path, run these in a working copy.

```sh
arduino-cli core update-index --additional-urls https://espressif.github.io/arduino-esp32/package_esp32_index.json
arduino-cli core install esp32:esp32@3.3.7 --additional-urls https://espressif.github.io/arduino-esp32/package_esp32_index.json
python3 hardware/build.py
python3 installer/build.py
```

The build script sets ESP32-S3, USB hardware CDC and CDC at boot, 16 MB flash, OPI PSRAM and the 3 MB application partition. See [manifest](firmware/manifest.json) for the complete board string, build ID, source hashes and four flash addresses. The supplied build used 2,999,974 of 3,145,728 application bytes, leaving little space for extra code. The app image is 3,000,128 bytes including its binary wrapper. Different compilers, paths and build times may change compiled bytes. Rebuilding does not write to the board. Read the setup guide before any installation.

The main sketch is [ConradField.ino](hardware/ConradField/ConradField.ino). Board.h controls display, RTC, touch and serial I/O. Probe.h handles read-only requests and validation. App.h and Views.h manage the controls. Model.h runs inference using Packed.h, Weights.cpp and Sites.cpp. Log.h defines the versioned record and CSV format. Replay.h holds ten U.S. archive visits. Preserve license notices.

### Reproduce the analysis in Project

The included environment pins reflect CPython 3.13.3 on Apple Silicon. Binary Python packages, numerical libraries and tree serialization can differ across platforms. Use the matching versions for byte comparisons. Set up an environment outside the archive and run these commands from conrad_v8.

```sh
python3.13 -m venv ../../conrad-env
source ../../conrad-env/bin/activate
python -m pip install -r requirements.txt
python verify.py
python tests/reproduce.py
python tests/refit.py
python tests/parity.py --js
```

- `verify.py` checks the supplied file manifest if present, relative links, image hashes, station IDs, 39 reported comparisons, the additional four-network study, input locks, time and basin separation, available public files and regenerated pages.
- Run `python research/price_regions.py` after the regional analyses to compare sensor budgets at equal workload. Then run `python docs/cart.py` to refresh the embedded tables on the shopping page.
- To rerun only the new-watershed study, use `python research/agency_eval.py study` then `python research/agency_sensitivity.py` in a working Project copy. The original 64 WQP result downloads are in `research/agency/`. Processed snapshots and source manifests start with `data/agency_`. Check the eligibility counts in `results/agency_coverage.csv` alongside the catch counts in `results/agency_ranking.csv` and `results/agency_within.csv`.
- `tests/reproduce.py` reruns the studies and regenerates the portable files in a temporary copy. `tests/refit.py` independently refits all seven training stages from the processed historical snapshots in another temporary copy. Both accept an optional new folder path to keep intermediates. Refitting took about 15 minutes on the development machine. All 97 saved tree files and seven checkpoints matched exactly in that environment.
- `tests/parity.py --js` needs Node and a C++17 compiler. It regenerates results/parity.json. Across 76,690 model and record combinations, desktop C++, JS and the original Python scores produced identical decisions at both cutoffs. The browser table test separately runs the shipped engine on 4,603 historical visits.
- The training chain is train.py → context_model.py → enhance.py → season.py → freeze.py → research/review_band.py → research/compact.py. Never change a release specification to make an inconsistent file pass. Preserve this reference and use a separate version and new test records for future experiments.

The original archive and matching V7 scores are retained as processed snapshots. Repeating the oldest data collection or V7 scoring from scratch would need the older Conrad folders, historical service responses, weather caches and internet access. None is needed for the offline refit or study replay. The full ZIP omits redundant development caches, unprocessed Hong Kong files, partial requests and local URL sidecars. The corresponding source URLs, credits, limitations and inputs for the analysis are retained. Work from the snapshots to avoid changes in upstream reporting.

### Browser and document development in Project

The tests used Node 24.1.0, playwright-core 1.55.0 and a local Chrome installation. Set CHROME_PATH to your Chrome executable outside macOS. No running server, credentials or attached board are needed. Tests use isolated offline contexts and simulated ports.

```sh
npm install --prefix ../../conrad-tools --ignore-scripts playwright-core@1.55.0
export NODE_PATH="$(cd ../../conrad-tools/node_modules && pwd)"
for name in app cart guide pages regional pilot usb
do
  node "tests/$name.cjs" || exit 1
done
```

Use `python prototype/app.py`, `python docs/cart.py`, `python regional/build.py`, `python pilot/build.py`, `python docs/notes.py` and `python installer/build.py` for the individual HTML files. Guide.html and Markets.html are authored directly. To regenerate both PDFs in a working copy, run `python docs/shop.py` with ReportLab 4.4.9 installed, then `node docs/print.cjs` and `node docs/brief.cjs` with Chrome and appropriate Chinese fonts. To package this verified snapshot, run `python package_release.py` from an intact Project copy. Recompilation or editing the snapshot changes its checksums.

See [sources and third-party notices](Sources.html) for licensing and the original public programs. Keep the credits with extracts, especially the adapted Lao examples. Buyer interviews, partnership discussions and procurement remain proposals.
