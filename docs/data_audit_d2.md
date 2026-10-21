# Data audit: D2 EV vs ICE Vehicle Specs 2015 to 2026

**Status: not obtained.** The proposal says the source is still to be documented. A web search on 2026-10-21 found no dataset with this exact title.

Expected per the proposal: 15,301 vehicles, 63 makes, 3,079 models; columns for fuel, engine, drivetrain, transmission, MPG, CO2 g/mile, electric range.

## To do
- [ ] Locate the original file and record: uploader, URL, licence, download date
- [ ] Place it at `data/raw/d2_vehicles.csv`
- [ ] Verify: row count, make/model counts, CO2 vs 1/MPG correlation (expect ~0.998 for petrol), EV rows show 0 tailpipe CO2
- [ ] Check its origin (the proposal calls it US-style, which suggests EPA-derived data)
