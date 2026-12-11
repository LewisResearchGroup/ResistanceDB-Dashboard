ResistanceDB public data: licence and terms of use
====================================================

Version: 1.0, 11 December 2026
Applies to: the MIC dataset published at dashboard.resistancedb.org
(57 files, one per antimicrobial, described in section 3). Other data on this
website are not covered by this version.


1. Public domain dedication (CC0 1.0)
-------------------------------------

To the extent possible under law, the University of Calgary has waived all
copyright and related or neighbouring rights to the data listed above. This
work is published from: Canada.

The data are released under the Creative Commons CC0 1.0 Universal Public
Domain Dedication:

    https://creativecommons.org/publicdomain/zero/1.0/

You may copy, modify, distribute and use the data, including for commercial
purposes, without asking permission.


2. What this dedication covers
------------------------------

- The MIC dataset files described in section 3.

It does not cover:

- Any data that are not published on this website, including the
  access-controlled Calgary Bloodstream Infection Cohort dataset. Access to
  that dataset is by agreement; contact us at the address below.
- The ResistanceDB name and logo, and the names and logos of the University
  of Calgary, its partners and its funders.
- Patent rights. CC0 does not waive or license any patent.
- Content on this website that belongs to someone else and is marked as such.


3. The MIC dataset
------------------

What it is
- Antimicrobial susceptibility results for isolates from patients with
  bloodstream infections in the Calgary Zone, Alberta, Canada.
- The results are routine clinical laboratory results reported by Calgary
  Laboratory Services, now Alberta Precision Laboratories.

Isolates
- 30,430 isolates collected from 2006 to 2022, of three kinds:
  - First blood isolates: the first isolate of an organism from a
    patient's blood within a 30-day period.
  - Repeat blood isolates: a further blood isolate of the same
    organism from the same patient within 30 days of an earlier one.
  - Companion isolates: isolates from a site other than blood, for
    example urine, from patients with a bloodstream infection.
- The files do not say which kind each isolate is.

Files
- 57 comma-separated (CSV) files, one for each antimicrobial, at
  dashboard.resistancedb.org/data/mic/<antimicrobial>.csv
- Each row is one measurement. An isolate tested more than once for the
  same antimicrobial has one row for each measurement.
- A blank cell means no value was reported.
- Dataset version: generated 10 December 2026.

Columns
- isolate_id   A study identifier for the isolate. It is not a laboratory,
               specimen or patient number.
- mic          Minimum inhibitory concentration in mg/L, as reported by the
               laboratory.
- zone_mm      Disk diffusion zone diameter in millimetres. No row has both
               an MIC and a zone.
- method       The test method: VITEK 2, Disk diffusion, MicroScan, Etest or
               Not recorded. The method is worked out from the
               laboratory's panel code.
- note         Blank for most rows. It says when an isolate has more than
               one measurement for the antimicrobial, and marks
               trimethoprim-sulfamethoxazole values reported as the sum of
               the two drugs.

How MIC values are written
- A plain number (for example 2) is the measured value.
- "<=" or "<" before a number means the MIC is at or below, or below, the
  lowest concentration tested.
- ">=" or ">" before a number means the MIC is at or above, or above, the
  highest concentration tested.

Trimethoprim-sulfamethoxazole
- VITEK 2 values of 10 and above are the sum of the two drugs. These rows
  are marked in the note column.
- Etest and MicroScan values are the trimethoprim part only.
- The two scales are not converted. Use the method and note columns to tell
  them apart.

Antimicrobials (57)
- With MIC values (52): amikacin, amoxicillin-clavulanate, ampicillin,
  ampicillin-sulbactam, aztreonam, cefazolin, cefepime, cefixime,
  cefotaxime, cefoxitin, cefpodoxime, ceftaroline, ceftazidime,
  ceftazidime-avibactam, ceftobiprole, ceftolozane-tazobactam, ceftriaxone,
  cefuroxime, cephalothin, ciprofloxacin, clindamycin, cloxacillin,
  colistin, daptomycin, doxycycline, ertapenem, erythromycin, fusidic acid,
  gentamicin, imipenem, imipenem-relebactam, levofloxacin, linezolid,
  meropenem, moxifloxacin, mupirocin, nalidixic acid, nitrofurantoin,
  norfloxacin, penicillin, piperacillin, piperacillin-tazobactam,
  plazomicin, quinupristin-dalfopristin, rifampin, tetracycline,
  ticarcillin-clavulanate, tigecycline, tobramycin, trimethoprim,
  trimethoprim-sulfamethoxazole, vancomycin.
- With zone sizes only (5): azithromycin, cefiderocol, chloramphenicol,
  fosfomycin, minocycline.

What the files do not contain
- The organism (species) of each isolate.
- The date of collection.
- The susceptible, intermediate or resistant category.
- The instrument card or panel version.
- Any patient information.

Privacy
- The data are de-identified. They contain no names, health numbers, dates of
  birth or other direct identifiers.
- The rights of individuals under privacy law are not affected by CC0. We
  ask that you do not attempt to identify any person from these data, alone
  or in combination with other information.


4. No warranty
--------------

The data are provided "as is", with no warranty of any kind. They are routine
clinical laboratory results collected over many years with more than one test
method. They are for research and information only. We ask that they not be
used to guide the care of any patient.


5. How to cite (requested, not required)
----------------------------------------

CC0 does not require attribution. If you cite the source, please use this
format:

    University of Calgary. ResistanceDB: Calgary Bloodstream Infection
    Cohort MIC dataset. Version 10 December 2026.
    https://dashboard.resistancedb.org

We ask that you do not suggest that the University of Calgary, its
partners or its funders endorse your work.


6. Acknowledgements
-------------------

These data were generated through the project "Reducing the global burden of
infectious diseases through precision population health", funded by the
Government of Canada through Genome Canada, Genome Alberta and the Canadian
Institutes of Health Research, with the participation of Alberta Precision
Laboratories and Alberta Health Services.


7. Contact
----------

Alberta Centre for Advanced Diagnostics (ACAD)
acad@ucalgary.ca
University of Calgary
