"""Shared constants: cohort years, organisms, drugs and their display names."""

YEARS = (2006, 2022)

# The 16 pathogens of the manuscript (Figure 1, Supplementary Figure S1), most
# common first: (key, display name, short name, group, italic).
PATHOGENS = [
    ("E. coli", "Escherichia coli", "E. coli", "Gram-negative bacteria", True),
    ("S. aureus", "Staphylococcus aureus", "S. aureus", "Gram-positive bacteria", True),
    ("K. pneumoniae", "Klebsiella pneumoniae", "K. pneumoniae", "Gram-negative bacteria", True),
    ("S. pneumoniae", "Streptococcus pneumoniae", "S. pneumoniae", "Gram-positive bacteria", True),
    ("E. faecalis", "Enterococcus faecalis", "E. faecalis", "Gram-positive bacteria", True),
    ("GAS", "Group A Streptococcus", "GAS", "Gram-positive bacteria", False),
    ("P. aeruginosa", "Pseudomonas aeruginosa", "P. aeruginosa", "Gram-negative bacteria", True),
    ("GBS", "Group B Streptococcus", "GBS", "Gram-positive bacteria", False),
    ("E. faecium", "Enterococcus faecium", "E. faecium", "Gram-positive bacteria", True),
    ("K. oxytoca", "Klebsiella oxytoca", "K. oxytoca", "Gram-negative bacteria", True),
    ("GGS", "Group G Streptococcus", "GGS", "Gram-positive bacteria", False),
    ("C. albicans", "Candida albicans", "C. albicans", "Yeasts", True),
    ("N. glabrata", "Nakaseomyces glabrata", "N. glabrata", "Yeasts", True),
    ("GCS", "Group C Streptococcus", "GCS", "Gram-positive bacteria", False),
    ("Other Candida", "Other Candida species", "Other Candida", "Yeasts", False),
    ("GDS", "Group D Streptococcus", "GDS", "Gram-positive bacteria", False),
]

# Source ORGANISM value -> pathogen key. Anything not listed (coagulase-negative
# staphylococci, unidentified organisms) is outside the 16 and is excluded.
# The real data's ORGANISM vocabulary must be checked against this list; see
# docs/data-requirements.md.
PATHOGEN_OF_ORGANISM = {
    "Escherichia coli": "E. coli",
    "Staphylococcus aureus": "S. aureus",
    "Klebsiella pneumoniae": "K. pneumoniae",
    "Klebsiella pneumoniae complex": "K. pneumoniae",
    "Streptococcus pneumoniae": "S. pneumoniae",
    "Enterococcus faecalis": "E. faecalis",
    "Streptococcus pyogenes": "GAS",
    "Group A Streptococcus": "GAS",
    "Pseudomonas aeruginosa": "P. aeruginosa",
    "Streptococcus agalactiae": "GBS",
    "Group B Streptococcus": "GBS",
    "Enterococcus faecium": "E. faecium",
    "Klebsiella oxytoca": "K. oxytoca",
    "Klebsiella oxytoca complex": "K. oxytoca",
    "Group G Streptococcus": "GGS",
    "Candida albicans": "C. albicans",
    "Nakaseomyces glabrata": "N. glabrata",
    "Candida glabrata": "N. glabrata",
    "Group C Streptococcus": "GCS",
    "Candida parapsilosis": "Other Candida",
    "Candida tropicalis": "Other Candida",
    "Candida lusitaniae": "Other Candida",
    "Candida krusei": "Other Candida",
    "Candida guilliermondii": "Other Candida",
    "Group D Streptococcus": "GDS",
}

GROUPS = ["Gram-negative bacteria", "Gram-positive bacteria", "Yeasts"]

# Every susceptibility column in the source data, alphabetical.
DRUGS = [
    '5-Fluorocytosine', 'Amikacin', 'Amoxicillin',
    'Amoxicillin-clavulanate', 'Amphotericin B', 'Ampicillin', 'Ampicillin-sulbactam',
    'Anidulafungin', 'Azithromycin', 'Aztreonam', 'Caspofungin',
    'Cefazolin', 'Cefepime', 'Cefiderocol', 'Cefixime', 'Cefotaxime',
    'Cefoxitin', 'Cefpodoxime', 'Ceftaroline', 'Ceftazidime',
    'Ceftazidime-avibactam', 'Ceftobiprole', 'Ceftolozane-tazobactam',
    'Ceftriaxone', 'Cefuroxime', 'Cephalexin', 'Cephalothin',
    'Chloramphenicol', 'Ciprofloxacin', 'Clindamycin', 'Cloxacillin',
    'Colistin', 'Daptomycin', 'Doxycycline', 'Ertapenem', 'Erythromycin',
    'Fluconazole', 'Fosfomycin', 'Fusidic Acid', 'Gentamicin', 'Imipenem', 'Imipenem-relebactam',
    'Itraconazole', 'Ketoconazole', 'Levofloxacin', 'Linezolid',
    'Meropenem', 'Metronidazole', 'Micafungin', 'Minocycline',
    'Moxifloxacin', 'Mupirocin', 'Nalidixic Acid', 'Nitrofurantoin',
    'Norfloxacin', 'Penicillin', 'Piperacillin', 'Piperacillin-tazobactam',
    'Plazomicin', 'Posaconazole', 'Quinupristin-dalfopristin', 'Rifampin',
    'Streptomycin', 'Tetracycline', 'Ticarcillin-clavulanate',
    'Tigecycline', 'Tobramycin', 'Trimethoprim',
    'Trimethoprim-sulfamethoxazole', 'Vancomycin', 'Voriconazole'
]

# Display order of drugs on the Resistance tab: penicillins, cephalosporins,
# carbapenems, aminoglycosides, others, then antifungals. Drugs not listed
# follow alphabetically.
DRUG_ORDER = [
    'Penicillin', 'Ampicillin', 'Ampicillin-sulbactam', 'Amoxicillin', 'Amoxicillin-clavulanate', 'Cloxacillin',
    'Piperacillin', 'Piperacillin-tazobactam', 'Ticarcillin-clavulanate',
    'Cephalexin', 'Cephalothin', 'Cefazolin', 'Cefoxitin', 'Cefuroxime', 'Cefixime',
    'Cefpodoxime', 'Cefotaxime', 'Ceftriaxone', 'Ceftazidime', 'Cefepime',
    'Ceftaroline', 'Ceftobiprole', 'Ceftazidime-avibactam', 'Ceftolozane-tazobactam',
    'Cefiderocol', 'Aztreonam', 'Ertapenem', 'Imipenem', 'Imipenem-relebactam', 'Meropenem',
    'Gentamicin', 'Tobramycin', 'Amikacin', 'Plazomicin', 'Streptomycin',
    'Ciprofloxacin', 'Levofloxacin', 'Moxifloxacin', 'Norfloxacin', 'Nalidixic Acid',
    'Trimethoprim-sulfamethoxazole', 'Trimethoprim', 'Nitrofurantoin', 'Fosfomycin',
    'Erythromycin', 'Azithromycin', 'Clindamycin', 'Vancomycin', 'Daptomycin',
    'Linezolid', 'Quinupristin-dalfopristin', 'Tetracycline', 'Doxycycline',
    'Minocycline', 'Tigecycline', 'Chloramphenicol', 'Rifampin', 'Fusidic Acid',
    'Mupirocin', 'Metronidazole', 'Colistin',
    'Fluconazole', 'Itraconazole', 'Ketoconazole', 'Posaconazole', 'Voriconazole',
    'Anidulafungin', 'Caspofungin', 'Micafungin', 'Amphotericin B', '5-Fluorocytosine',
]

DRUG_ABBR = {
    '5-Fluorocytosine': '5FC', 'Amikacin': 'AMK', 'Amoxicillin': 'AMX',
    'Amoxicillin-clavulanate': 'AMC', 'Amphotericin B': 'AMB', 'Ampicillin': 'AMP',
    'Ampicillin-sulbactam': 'SAM', 'Imipenem': 'IPM', 'Imipenem-relebactam': 'IMR',
    'Anidulafungin': 'AND', 'Azithromycin': 'AZM', 'Aztreonam': 'ATM', 'Caspofungin': 'CAS',
    'Cefazolin': 'CFZ', 'Cefepime': 'FEP', 'Cefiderocol': 'FDC', 'Cefixime': 'CFM',
    'Cefotaxime': 'CTX', 'Cefoxitin': 'FOX', 'Cefpodoxime': 'CPD', 'Ceftaroline': 'CPT',
    'Ceftazidime': 'CAZ', 'Ceftazidime-avibactam': 'CZA', 'Ceftobiprole': 'BPR',
    'Ceftolozane-tazobactam': 'C/T', 'Ceftriaxone': 'CRO', 'Cefuroxime': 'CXM',
    'Cephalexin': 'LEX', 'Cephalothin': 'CEF', 'Chloramphenicol': 'CHL',
    'Ciprofloxacin': 'CIP', 'Clindamycin': 'CLI', 'Cloxacillin': 'CLO', 'Colistin': 'CST',
    'Daptomycin': 'DAP', 'Doxycycline': 'DOX', 'Ertapenem': 'ETP', 'Erythromycin': 'ERY',
    'Fluconazole': 'FLC', 'Fosfomycin': 'FOF', 'Fusidic Acid': 'FUS', 'Gentamicin': 'GEN',
    'Itraconazole': 'ITC', 'Ketoconazole': 'KTC', 'Levofloxacin': 'LVX', 'Linezolid': 'LZD',
    'Meropenem': 'MEM', 'Metronidazole': 'MTZ', 'Micafungin': 'MCF', 'Minocycline': 'MIN',
    'Moxifloxacin': 'MXF', 'Mupirocin': 'MUP', 'Nalidixic Acid': 'NAL',
    'Nitrofurantoin': 'NIT', 'Norfloxacin': 'NOR', 'Penicillin': 'PEN',
    'Piperacillin': 'PIP', 'Piperacillin-tazobactam': 'TZP', 'Plazomicin': 'PLZ',
    'Posaconazole': 'POS', 'Quinupristin-dalfopristin': 'SYN', 'Rifampin': 'RIF',
    'Streptomycin': 'STR', 'Tetracycline': 'TCY', 'Ticarcillin-clavulanate': 'TIM',
    'Tigecycline': 'TGC', 'Tobramycin': 'TOB', 'Trimethoprim': 'TMP',
    'Trimethoprim-sulfamethoxazole': 'SXT', 'Vancomycin': 'VAN', 'Voriconazole': 'VRC',
}

# Age bands (lower bound inclusive) used for filtering.
AGE_BANDS = [(0, "0-17"), (18, "18-39"), (40, "40-59"), (60, "60-79"), (80, "80+")]

MORTALITY_COL = "OUTCOME: ThirtyDay_Death"

# Columns the cohort construction needs (see pipeline/cohort.py and
# docs/data-requirements.md). Names for the real data are still to be confirmed.
PATIENT_COL = "PATIENT_ID"           # de-identified patient identifier
LINKED_COL = "AHS_MATCHED"           # isolate linked to AHS health records
POLYMICROBIAL_COL = "OUTCOME: multiple_organisms"
ACQUISITION_COL = "ACQUISITION"      # community onset / healthcare-associated / hospital-acquired
ACQUISITIONS = ["Community onset", "Healthcare-associated", "Hospital-acquired"]

# The minimum cohort extract for the Overview tab: the cohort steps and the
# acquisition split. Resistance is not in it: the Resistance tab reads the
# separate, organism-free MIC table (pipeline/resistance.py).
MINIMAL_COLUMNS = ["COLLECT_DTM", "YEAR", "ORGANISM", PATIENT_COL, LINKED_COL, POLYMICROBIAL_COL,
                   ACQUISITION_COL]

# Last collection date in the study; 30-day mortality excludes the final 30 days.
STUDY_END = "2022-10-14"
EPISODE_DAYS = 30

