.PHONY: install mock-data mic-apl cohort-apl aggregate-apl release-apl use-release aggregate demo dev build preview test screens screens-install check-node

DATA ?= data/APL-dashboard-data.parquet
POPULATION ?= data/population.parquet
AGE_STD ?= data/age-standardized-incidence.csv
AGE_SEX ?= data/age-sex-incidence.csv
TREAT_DAY ?= data/treatment-by-day.csv
TREAT_72H ?= data/treatment-72h.csv
MIC ?= data/mic-isolates.csv
# Real data, kept apart from the mock files above so `make aggregate` stays synthetic.
APL_MIC ?= data/apl-mic-isolates.csv
APL_ZONES ?= data/apl-zone-isolates.csv
APL_MEASUREMENTS ?= data/apl-measurements.csv
APL_COHORT ?= data/apl-cohort.parquet
# Private: each isolate's ID per drug, the only link between the downloads (pipeline/drug_ids.py).
DRUG_IDS ?= $(HOME)/Workspace/RID/APL_Genomics/private/id_crosswalk.csv
SUMMARY ?= web/public/data/resistancedb.json
EXPORT ?= data/export

# Fail fast with a clear message instead of a cryptic Vite syntax error.
check-node:
	@node -e 'const m=+process.versions.node.split(".")[0]; if (m<20) { console.error("Node "+process.version+" is too old; need 20+ (run: nvm use)"); process.exit(1) }'

install: check-node
	uv sync
	cd web && npm ci

# Synthetic cohort with the same schema as the real one (refuses to overwrite).
mock-data:
	uv run python -m pipeline.mock_data --out-dir data

# The MIC and zone tables from the APL genomics AST export (every isolate,
# index or not; the organism is not read). Usage: make mic-apl APL=/path/to/deidentified
mic-apl:
	uv run python -m pipeline.apl_mic --ast $(APL)/ast_results.parquet --isolates $(APL)/isolates.parquet --out $(APL_MIC) --zones-out $(APL_ZONES) \
		--measurements-out $(APL_MEASUREMENTS)

# The minimum cohort extract for the Overview from the APL/AHS outcomes table.
# Usage: make cohort-apl OUTCOMES=/path/to/..._Outcomes_and_SeverityScores.csv
cohort-apl:
	uv run python -m pipeline.apl_cohort --outcomes $(OUTCOMES) --out $(APL_COHORT)

# The summary from the real data (local only; `make aggregate` goes back to mock).
# No real population file yet, so the mock one is not mixed in.
aggregate-apl:
	$(MAKE) aggregate DATA=$(APL_COHORT) MIC=$(APL_MIC) POPULATION=data/apl-population.parquet

# The public release of the real data: release/resistancedb.json and
# release/mic/, committed and published by the deploy, with only what
# pipeline/release.py lets through. The same tables, readable, go in
# release/tables/ to check before committing. Inputs not in the release are
# not read at all ("none"), so nothing from the mock files can slip in.
RELEASE ?= release
release-apl:
	uv run python -m pipeline.aggregate --release --data $(APL_COHORT) --mic $(APL_MIC) --zones $(APL_ZONES) \
		--measurements $(APL_MEASUREMENTS) --drug-ids $(DRUG_IDS) --population none --age-standardized none --age-sex-incidence none \
		--treatment-by-day none --treatment-72h none --out $(RELEASE)/resistancedb.json

# Put the release in the site's data folder, as the deploy does: the summary and
# the downloads only (release/tables/ is for review). Then make dev or make build
# shows exactly what goes live.
use-release:
	uv run python -m pipeline.release $(RELEASE)
	rm -rf web/public/data
	mkdir -p web/public/data
	cp -r $(RELEASE)/resistancedb.json $(RELEASE)/mic web/public/data/

# Row-level parquet -> the summary JSON the website reads, plus the same
# tables as CSV and Parquet in $(EXPORT) for checking.
aggregate:
	uv run python -m pipeline.aggregate --data $(DATA) --population $(POPULATION) --age-standardized $(AGE_STD) --age-sex-incidence $(AGE_SEX) --treatment-by-day $(TREAT_DAY) --treatment-72h $(TREAT_72H) --mic $(MIC) --out $(SUMMARY) --export-dir $(EXPORT)

# Synthetic data end to end, for development.
demo:
	test -f $(DATA) || $(MAKE) mock-data
	$(MAKE) aggregate

dev: check-node
	cd web && npm run dev

build: check-node
	cd web && npm run build

preview: check-node
	cd web && npm run preview

test: check-node
	uv run pytest -q
	cd web && npm test

# The built site's layout at 27 phone, tablet and laptop sizes (tests/screens.py).
# BROWSERS="chromium webkit" adds Safari's engine; SHOTS=dir keeps screenshots.
# The first time, install the browsers: make screens-install BROWSERS="chromium webkit"
# (WebKit needs system libraries; in CI they come with --with-deps.)
PLAYWRIGHT ?= 1.65.3
BROWSERS ?= chromium
screens: build
	uv run --with playwright==$(PLAYWRIGHT) python tests/screens.py --browsers "$(BROWSERS)" $(if $(SHOTS),--shots $(SHOTS))

screens-install:
	uv run --with playwright==$(PLAYWRIGHT) playwright install $(if $(CI),--with-deps) $(BROWSERS)
