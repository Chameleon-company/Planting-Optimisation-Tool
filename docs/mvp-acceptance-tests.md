# MVP Acceptance Test Script

## Overview

This script lets the Product Owner and the team check that the T3 2026 MVP works as agreed. Each test says who to log in as, what to do and what should happen, with space to record the result.

The MVP requirements come from US-079 (#616) and are delivered through US-083 (#630) and US-084 (#640).

**Status: draft.** Some features are still being built, so a few steps will be updated once the screens exist. Steps that depend on a decision still to be made say so and link the task where it will be decided.

## Scope

| Requirement | What it covers | Tasks |
|---|---|---|
| BR-01 | Accurate species recommendations | #655, #656 |
| BR-02 | Accurate baseline tree count | #651, #652, #653, #654 |
| BR-03 | Additional planting capacity per species | #633, #634, #635, #676, #677, #678 |
| BR-04 | Farm ID and farmer ID on the farm report | #647, #648, #649, #636 |
| BR-34 | Privacy rules for farmer details (a condition of BR-04) | #647, #650 |
| BR-05 | Boundary map and future planting capacity in the farm report | #637 |
| BR-06 | Everything working end to end for the Product Owner to test | #638, #639 |
| BR-35 | Agroforestry-based recommendations | #641 to #646 |
| BR-36 | Data security | To be added by the Project Lead |

Other requirements, including the VPA-level plan (BR-25) and bulk reports (#617), are not part of the MVP and are not tested here.

---

## Before you start

### Environment

- Run the tests on the environment agreed with the Project Lead.
- Never run these tests on the live production site. Several tests import files or edit farms.
- Tests that use real data (marked **Staging only**) are run only on the private staging environment, where the Project Lead loads the data. Testers use app logins, never the data files.

### Test accounts

You need one account for each role: **Admin**, **Supervisor** and **Officer**. Some tests also check what a logged-out visitor sees.

Test account details are shared privately by the Project Lead. **Never write usernames or passwords in this file, in GitHub or in team chats.**

### Test data

Use synthetic (made-up) data only. The synthetic dataset should include these farms:

| Label | What it needs |
|---|---|
| Farm A | Full data: boundary, environmental values, a linked farmer ID and a VPA. No planned trees recorded at the start. |
| Farm B | Missing data: no boundary and some environmental values missing |
| Farm C | An agroforestry practice and crops recorded, including a sun-loving crop |
| Farm D | No agroforestry practice or crops recorded |
| Farm E | A different farmer from Farm A |
| Farm F | No linked farmer and no VPA |
| Farm G | A linked farmer ID, but not linked to the Officer test account |

Officers can only open their own farms, so link Farms A to F to the Officer test account. Do not link Farm G to the Officer.

For BR-03, load a synthetic species list by VPA (#678) where Farm A's VPA grows some of Farm A's Top fit species this season but not all of them, and at least one is marked "Plant with care".

Record the actual farm IDs used in the results summary at the end.

Several tests change farm data:

- **Farm A:** AT-01-3, AT-02-1, AT-02-4, AT-02-5, AT-03-2 and AT-06-1.
- **The farm used in AT-03-4**, if you raise its baseline count.
- **Farm C:** AT-35-1 and AT-35-5.

Restore the original values after each of these tests, or reload the synthetic data before each run, so later tests are not affected.

### Recording results

For each test, record:

- **Result:** Pass, Fail or Blocked (cannot be run yet).
- **Comments:** what you saw, especially for a Fail.
- **Defect:** the GitHub issue raised for each Fail.

---

## BR-01: Accurate species recommendations

| ID | Log in as | Steps | Expected result | Result | Comments |
|---|---|---|---|---|---|
| AT-01-1 | Officer | 1. Open **Recommendations**.<br>2. Choose Farm A. | Recommended species are listed with their scores. No species appears in both the recommended and the excluded lists. | | |
| AT-01-2 | Officer | 1. Open **Recommendations** for Farm A.<br>2. Look at the excluded species. | Each excluded species shows the reason it was excluded. | | |
| AT-01-3 | Admin | 1. Note Farm A's recommendations.<br>2. Edit Farm A and change one environmental value, such as pH, so a recommended species falls outside its range.<br>3. Open **Recommendations** again. | The affected species is no longer recommended, and the reason is shown. | | |
| AT-01-4 | Admin<br>**Staging only** | 1. Open **Recommendations** for each of the Product Owner's test farms.<br>2. Ask the field team whether the top recommended species suit each farm. | The field team agrees the top species suit the farm on at least 80% of the test farms (Product Owner, 15 Dec). No excluded or "Plant with care" species appears in any mix. Only summary results are recorded here, with no farm details. | | |

## BR-02: Accurate baseline tree count

| ID | Log in as | Steps | Expected result | Result | Comments |
|---|---|---|---|---|---|
| AT-02-1 | Admin | 1. Open **Farms** and edit Farm A.<br>2. Enter a baseline tree count of 120 and save.<br>3. Reopen Farm A. | The count shows 120. | | |
| AT-02-2 | Admin | 1. Edit Farm A.<br>2. Try entering -5, then 12.5, then "abc". | Each value is rejected with a clear message, and nothing is saved. | | |
| AT-02-3 | Supervisor, then Officer | 1. Open **Farms** and try to edit Farm A's baseline tree count. | Neither role can change the count. | | |
| AT-02-4 | Admin | 1. Open the **Sapling Calculator** for Farm A and note the additional capacity.<br>2. Change the baseline tree count by 50 and save.<br>3. Run the calculator again. | Additional capacity goes down by 50. It never drops below 0, even when the count is larger than the farm's capacity. | | |
| AT-02-5 | Admin | 1. Register a new farm, then open it.<br>2. Edit Farm A, clear its baseline tree count and save.<br>3. Download Farm A's PDF report. | The register form has no baseline tree count field, and the new farm's count shows "Not recorded", not 0. Farm A's count also shows "Not recorded". The report says "Not recorded", with a note that the capacity assumes no existing trees. | | |
| AT-02-6 | Admin<br>**Staging only** | 1. Compare the baseline counts for the Product Owner's test farms with the reference counts, as described in #653. | The tool's count is within ±10% of the field count on each test farm (Product Owner, 15 Dec). Only summary results are recorded here. | | |

## BR-03: Additional planting capacity per species

| ID | Log in as | Steps | Expected result | Result | Comments |
|---|---|---|---|---|---|
| AT-03-1 | Officer | 1. Open **Recommendations** for Farm A. | Three mixes are shown (Balanced first, then More species and Best match only). Each shows a whole number of trees per species and a total. Only Top fit species that Farm A's VPA is growing this season are included. | | |
| AT-03-2 | Officer | 1. Add up each mix for Farm A.<br>2. Edit Farm A, record 100 planned trees for the season, and save.<br>3. Open **Recommendations** again and add up each mix. | Step 1: each mix adds up to the farm's additional capacity, and the app says the numbers are based on capacity. Step 3: each mix adds up to 100, and the app says they are based on the farmer's planned trees. | | |
| AT-03-3 | Officer | 1. Look at Farm A's excluded and "Plant with care" species. | Excluded species, "Plant with care" species and species the VPA is not growing this season get no trees in any mix. "Plant with care" species are listed separately, with the reason. | | |
| AT-03-4 | Officer | 1. Open a farm with zero additional capacity (or set its baseline count above its capacity). | No mix is shown, and a clear message says why, not a blank or an error. | | |
| AT-03-5 | Officer | 1. Download Farm A's PDF report from **Recommendations**. | The mixes, totals and seedlings to collect (including the spare percentage) match the app. The report notes that the numbers assume block planting at 3 x 3 m spacing. | | |
| AT-03-6 | Admin | 1. Set up synthetic farms matching the worked examples agreed in #633 (Farms X, Y and Z and the zero-capacity farm), with the default settings.<br>2. Check the numbers in each mix and the seedlings to collect. | The app gives the same numbers as the worked examples, including 1,100 seedlings for Farm X. | | |
| AT-03-7 | Officer | 1. Open **Recommendations** for Farm F (no VPA linked). | The suitable species and the farm's total capacity are shown, with the note "No VPA linked – link this farm to a VPA to see the planting plan." No mixes or seedling numbers are shown (Product Owner, 15 Dec). | | |

## BR-04: Farm ID and farmer ID on the farm report

| ID | Log in as | Steps | Expected result | Result | Comments |
|---|---|---|---|---|---|
| AT-04-1 | Admin | 1. Import the synthetic farmer and VPA CSV file. | Valid rows are linked to the right farms. Invalid, duplicate or unmatched rows are listed with a reason and are not imported. | | |
| AT-04-2 | Admin | 1. Import the same file again. | No duplicates are created. | | |
| AT-04-3 | Admin | 1. Import a synthetic file with an extra column, such as a farmer name or payment details. | The extra column is not stored anywhere in the app. | | |
| AT-04-4 | Supervisor, then Officer | 1. Try to import the CSV file. | Neither role can run the import. | | |
| AT-04-5 | Admin | 1. Download Farm A's PDF report. | It shows Farm A's programme farm code (RM-0000 format) and farmer ID (the TreeO2 card ID) from the import (see #647). It no longer shows an app user's name as "Farm Owner". | | |
| AT-04-6 | Admin | 1. Download the reports for Farm A and Farm E. | Each report shows its own farmer's ID. | | |
| AT-04-7 | Admin | 1. Download Farm F's report. | The farmer ID shows "Not recorded". | | |

## BR-34: Privacy rules for farmer details

The rules for who may see farmer IDs and names are agreed in #647.

| ID | Log in as | Steps | Expected result | Result | Comments |
|---|---|---|---|---|---|
| AT-34-1 | Admin, Supervisor, Officer | 1. Open Farm A in **Farms**.<br>2. Search for Farm A.<br>3. Download Farm A's PDF report. | All three roles see Farm A's farmer ID in all three places: the Admin and Supervisor because they can see it on any farm they can access, and the Officer because Farm A is linked to them. | | |
| AT-34-2 | Logged out | 1. Try to open a farm or a report without logging in. | Nothing is shown, and you are asked to log in. | | |
| AT-34-3 | Admin | 1. Download reports for Farms A, E and F. | No report contains a farmer name. | | |
| AT-34-4 | Admin | 1. Import or edit farmer details.<br>2. Open **Admin**, then **Logs**. | The log entries do not contain farmer IDs or farmer names. | | |
| AT-34-5 | Admin, then Supervisor | 1. Only if farmer names are added later: open a farm that has a farmer name. | Only the Admin sees the name. The Supervisor does not see it on the farm page, in search or in the report, and sees nothing in its place. | | |
| AT-34-6 | Officer | 1. Note Farm G's farm ID (ask the Admin).<br>2. Try to open Farm G in **Farms**.<br>3. Try to open a made-up farm ID that does not exist.<br>4. Search for Farm G.<br>5. Try to download Farm G's PDF report. | Farm G gives the same response as the made-up farm ID ("Farm not found"), so the Officer cannot tell that Farm G exists. Farm G does not appear in search, and the Officer does not see its farmer ID anywhere. | | |

## BR-05: Boundary map and future planting capacity in the report

| ID | Log in as | Steps | Expected result | Result | Comments |
|---|---|---|---|---|---|
| AT-05-1 | Officer | 1. Download Farm A's PDF report. | The boundary map appears and matches Farm A's boundary in the app. | | |
| AT-05-2 | Officer | 1. Run the **Sapling Calculator** for Farm A with 3 m x 3 m spacing and the default maximum slope.<br>2. Compare it with the report. | The future planting capacity in the report matches the calculator. | | |
| AT-05-3 | Officer | 1. Download Farm B's PDF report. | Missing maps or values show a clear message, not a blank or an error. | | |

## BR-35: Agroforestry-based recommendations

The expected results follow the rules agreed with the Product Owner in #641.

| ID | Log in as | Steps | Expected result | Result | Comments |
|---|---|---|---|---|---|
| AT-35-1 | Officer | 1. Edit Farm C.<br>2. Choose its agroforestry practice and crops from the lists, then save.<br>3. Reopen Farm C. | The practice and crops are saved and shown. | | |
| AT-35-2 | Officer | 1. Open **Recommendations** for Farm C (which grows a sun-loving crop). | A species that would cast dense shade on that crop is shown as **Cautionary**, with the reason. | | |
| AT-35-3 | Officer | 1. Open **Recommendations** for Farm C. | Any species the agreed rules exclude for this practice or crop is shown as **Not recommended**, with the reason. | | |
| AT-35-4 | Officer | 1. Open **Recommendations** for Farm D (no practice or crops). | No species is marked down because of agroforestry, and general agroforestry notes are shown. | | |
| AT-35-5 | Officer | 1. Change Farm C's crops and save.<br>2. Open **Recommendations** again. | The recommendations update to match the new crops. | | |
| AT-35-6 | Officer | 1. Download Farm C's PDF report. | It shows the practice, the crops and the same Cautionary and Not recommended reasons as the app. | | |

## BR-36: Data security

| ID | Log in as | Steps | Expected result | Result | Comments |
|---|---|---|---|---|---|
| AT-36-1 | Developer | 1. Follow the local setup steps in the README on a fresh copy of the repository. | Setup loads synthetic data only, and the app works. | | |
| AT-36-2 | Developer | 1. Run the backend, data science, GIS and frontend automated tests. | All tests pass using synthetic data. | | |
| AT-36-3 | Project Lead | 1. Confirm the data-handling actions agreed with the Product Owner are complete. | The Project Lead confirms it in writing. | | |
| AT-36-4 | Developer | 1. On a test branch, try to commit a farm data file. | The automated check blocks the commit. | Blocked | Waiting on #670. |
| AT-36-5 | Not logged in<br>**Staging only** | 1. Try to register a new account on staging. | Public sign-up is turned off. Only invited users can log in. | Blocked | Waiting on #671. Agreed with the Project Lead: staging is invite-only, with a setting in #671 that turns the register endpoint off. If that isn't ready before the coding cut-off, staging keeps register-and-approve, and this expected result will be updated to match. |

## BR-06: Working end to end

| ID | Log in as | Steps | Expected result | Result | Comments |
|---|---|---|---|---|---|
| AT-06-1 | Admin, then Officer | 1. As Admin, import the synthetic farmer and VPA file and enter Farm A's baseline tree count.<br>2. As Officer, record Farm A's agroforestry practice and crops.<br>3. Open **Recommendations** for Farm A.<br>4. Download the PDF report. | Each step works without errors. The report matches what the app shows: farm ID, farmer ID, recommendations, species mixes, boundary map and agroforestry reasons. | | |
| AT-06-2 | Developer | 1. Check the latest automated test results on GitHub for `master`. | All frontend and backend checks pass. | | |
| AT-06-3 | Project Lead | 1. Give the Product Owner access to the agreed environment, test accounts and this script. | Done by 15 January 2027 (date to be confirmed). | | |

---

## Results summary

| Requirement | Tests | Passed | Failed | Blocked | Defects raised |
|---|---|---|---|---|---|
| BR-01 | 4 | | | | |
| BR-02 | 6 | | | | |
| BR-03 | 7 | | | | |
| BR-04 | 7 | | | | |
| BR-34 | 6 | | | | |
| BR-05 | 3 | | | | |
| BR-35 | 6 | | | | |
| BR-36 | 5 | | | | |
| BR-06 | 3 | | | | |

**Tested on:** environment, date, synthetic farm IDs used

## Dry run

Before the Product Owner tests, someone outside the MVP build team runs this script and records their feedback here.

| Tester (role) | Date | Feedback | Changes made |
|---|---|---|---|
| | | | |

## Approval

| Role | Decision | Date |
|---|---|---|
| Project Lead | | |
| Product Owner | | |
