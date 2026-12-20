# Branch and ATM data

`branches.csv` (1,233 rows) and `atms.csv` (238 rows) are the official Sonali Bank PLC lists
from <https://www.sonalibank.com.bd/inland_branch.php> and <https://www.sonalibank.com.bd/atm_location.php>,
collected on 14 December 2026 by the team's data member (Member 2, Phase 8) and shared with the team.
Values are copied as published. Missing values are left empty, never filled in.

`Model/location_db.py` imports these files into `storage/locations.db` (SQLite) and searches them.
