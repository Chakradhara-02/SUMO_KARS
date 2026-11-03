# NGSIM provenance

Source: FHWA NGSIM, https://catalog.data.gov/dataset/next-generation-simulation-ngsim-vehicle-trajectories-and-supporting-data
Schema: https://data.transportation.gov/api/views/8ect-6jqj/columns.json
The catalogue lists CC BY-SA 3.0 for the data. Raw data remain outside Git; record the source licence and attribution when distributing derived data.

User-supplied CSV SHA-256: ce01bce677c20500ce1303b74bb9f8171c2bf33683e836bc5bbdae2940cdbcc0.
Observed 30 October 2026: 1,072,897 source records; 5 malformed records quarantined; 32,440 exact duplicates removed; 1,040,452 valid unique records. No conflicting keys remain under (location, frame/time origin, vehicle ID, frame ID). Unique rows: Peachtree 873,887; US-101 166,565. This is a mixed subset of the catalogue, not all four sites and not an identified author subset.

Five frame/time origins separate collection timelines. Reused vehicle IDs must not be joined across them. Optional arterial section/direction/movement fields are absent for US-101. Lane codes 0/9999 and other non-straight eligibility cases are preserved and flagged, not blindly mapped to lanes. Peachtree timestamp magnitude disagrees with epoch-milliseconds metadata; use verified relative 100 ms differences in an explicitly selected window, never silently multiply the entire timestamp column.

The raw export is not edited or committed. metadata/ngsim_columns.json preserves official field descriptions. outputs/ngsim_validated/profile.json and quarantine.csv contain actual checks. notebooks/NGSIM_DATA_QUALITY.ipynb is an unexecuted inspectable companion to the same tested importer; the CLI checks were executed.

```powershell
python tools/campaigns/ngsim_dataset.py "C:\Users\srini\Downloads\export.csv" --output outputs/ngsim_validated
python tools/campaigns/ngsim_dataset.py "C:\Users\srini\Downloads\export.csv" --output outputs/ngsim_peachtree_window --location peachtree --origin 1163030300 --vehicle 75 --start-frame 443 --frames 31 --section 1 --direction 2
```

Extraction explicitly records the raw file hash, source record numbers, origin/rotation, SI conversion, selected frames and velocity policy. Straight local tangent inference is a declared map reconstruction, not recovery of the paper's original road map. Initial scalar speed comes from the source velocity field; transverse velocity comes from transformed position differences without clipping or hidden smoothing. Measurement inconsistency remains visible.
