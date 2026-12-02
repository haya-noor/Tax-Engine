# Data shared by all states

Washington uses only the Department of Revenue's files in
`taxengine/states/washington/dor-files/`; nothing here is needed for it.

## Optional rate tables: `zip5/`

For a state with no source of its own, put official ZIP-code rate tables here,
one `TAXRATES_ZIP5_<STATE>*.csv` per state, in `data/zip5/`. The engine reads
that folder when it exists; set `TAXENGINE_RATES_DIR` or pass `--rates-dir` to
use another folder. State-specific data lives in `taxengine/states/<state>/`.
