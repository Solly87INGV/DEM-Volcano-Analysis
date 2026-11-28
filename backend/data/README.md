**GVP Holocene snapshot**  
Static, versioned snapshot of the Smithsonian Global Volcanism Program (GVP)  
   
 Holocene volcano list. Used by MorphoVolc 2.0 to resolve a vnum entered by the  
   
 operator into a primary volcano type, which in turn drives the  
   
 GVP-informed preset selection in `backend/scripts/volume_unified.py` (see  
   
 `gvp_profile_mapping.md` §2).  
**Why a static snapshot**  
- Reproducibility is a first-class concern of the accompanying paper. A run  
   
 performed today must yield the same preset resolution one year from now  
   
 regardless of upstream GVP changes.  
- GVP Holocene classifications change on a scale of years, not weeks.  
- The full Holocene list is small (\~1500 records), so a JSON snapshot fits  
   
 well under 1 MB and loads into memory in milliseconds at server startup.  
- Offline / air-gapped Docker deployments are supported by default.  
**File layout**  
`gvp_holocene.json` is a single JSON object with two top-level keys:  
- `_meta` — snapshot metadata (source URL, snapshot date, record count,  
   
 version, notes).  
- `records` — array of volcano records. Each record has:  
  - `vnum` (string, GVP volcano number, always used as string to preserve  
   
 leading zeros)  
  - `name`  
  - `primary_volcano_type` (raw GVP string, e.g. `"Shield"`, `"Caldera(s)"`,  
 `"Stratovolcano"`)  
  - `country`, `region`, `subregion`  
  - `latitude`, `longitude`, `elevation_m`  
  - `type_verified` (bool) — `true` when the classification has been  
   
 cross-checked against the current GVP export; `false` for bootstrap  
   
 entries that must still be verified.  
\## Current state  
   
\`gvp_holocene.json\` (snapshot version \`1.1.0-holocene-full-5.3.6\`) contains  
1217 records:  
   
\- 1215 records from the Holocene Volcano List export of Volcanoes of the World  
  v. 5.3.6, downloaded on 4 August 2026 from  
  \<https://volcano.si.edu/list_volcano_holocene.cfm> (Excel export);  
\- 2 Pleistocene calderas of the benchmark that are not in the Holocene list,  
  added from their GVP volcano pages: Valles (327010) and Long Valley (323822).  
   
Each record also carries \`landform\`, \`region_group\`, \`last_known_eruption\`,  
\`activity_evidence\`, \`tectonic_setting\`, \`dominant_rock_type\` and \`source\`.  
Only \`primary_volcano_type\` (and the coordinates, for the seed) is used by the  
code; \`landform\` is kept for information and is not used for preset selection.  
   
The snapshot is frozen: it was not updated when GVP released v. 5.4.0, so that  
presets, and hence the benchmark results of MorphoVolc 2.0 v0.5.2, remain  
reproducible. Volcano types not covered by the mapping (e.g. "Volcanic field",  
"Fissure vent") fall back to the continental presets; no benchmark volcano  
belongs to them.  
**Refreshing from the real GVP export**  
1. Download the latest Holocene volcano list from  
   
 [https://volcano.si.edu/list_volcano_holocene.cfm (Excel export).](https://volcano.si.edu/list_volcano_holocene.cfm "https://volcano.si.edu/list_volcano_holocene.cfm")  
2. Run the ingest script (from the backend/ directory):  
3.   
```  
python scripts/gvp_snapshot_ingest.py \  
     --input path/to/GVP_Volcano_List_Holocene.xlsx \  
     --output data/gvp_holocene.json  
   
```  
4. Commit the updated `gvp_holocene.json` and update `_meta.snapshot_date`  
   
 and `_meta.snapshot_version` (semver).  
5. Re-run the benchmark: any change in `primary_volcano_type` for a  
   
 benchmark volcano will surface in `metrics.json` under  
   
 `meta.preset_selection` and must be reviewed.  
**Integrity note**  
The mirror of the Python type→preset mapping lives in  
   
 `backend/gvp/client.js` (function `resolvePresetsForType`) and must be  
   
 kept in sync with `_GVP_TYPE_TO_PRESETS` and `_normalize_gvp_type` in  
   
 `volume_unified.py`. The client.js function is used **only** to return  
   
 a UI hint via `GET /api/gvp/:vnum`; the actual preset selection at  
   
 compute time is always performed by the Python code from the `GVP_TYPE`  
   
 env var.  
