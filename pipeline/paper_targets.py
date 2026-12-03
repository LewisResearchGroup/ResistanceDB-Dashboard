"""Numbers from the manuscript that the synthetic data is calibrated to.

Westlund et al., "Population Changes in Antimicrobial Resistance have Minimal
Impacts within Bloodstream Infections ..." (manuscript dated 2026-11-05).

The figures take precedence over the text when they disagree. "Exact" values
are printed in a figure; "read" values were read by eye from a plot and are
good to about +/-3 units. Replace read values when the source tables are
available. ``tests/test_paper_targets.py`` checks that the synthetic data,
after the paper's processing (pipeline/cohort.py), reproduces these.
"""

YEARS = list(range(2006, 2023))

# Supplementary Figure S1, cohort selection (exact).
FLOW = {
    "raw": 39_495,               # BSI isolates from APL
    "unlinked": 3_749,           # not matched with AHS data
    "non_index": 2_832,          # repeat isolates within a 30-day episode
    "polymicrobial": 3_266,
    "cons": 3_590,               # coagulase-negative staphylococci
    "unknown_species": 9,
    "repeat_in_year": 233,       # 26,049 - 25,816: same species, patient and year
    "final": 25_816,
}
PATIENTS = 23_743                # methods text and Figure 3 caption

# Supplementary Figure S1, isolates per species per patient per year (exact).
SPECIES_COUNTS = {
    "E. coli": 9_930, "S. aureus": 6_201, "K. pneumoniae": 1_953, "S. pneumoniae": 1_655,
    "E. faecalis": 1_199, "GAS": 1_055, "P. aeruginosa": 741, "GBS": 813,
    "E. faecium": 506, "K. oxytoca": 499, "GGS": 372, "C. albicans": 276,
    "N. glabrata": 189, "GCS": 207, "Other Candida": 115, "GDS": 105,
}

# Figure 1A (and S3A), crude incidence per 100,000 residents, all 16 pathogens
# (read). The text quotes 88.2 (2006) and 104.1 (2021), which does not match
# the figure; the figure is used.
INCIDENCE = {
    2006: 93.0, 2007: 93.5, 2008: 86.9, 2009: 86.3, 2010: 88.0, 2011: 96.3,
    2012: 110.6, 2013: 111.5, 2014: 115.7, 2015: 122.8, 2016: 118.3, 2017: 124.0,
    2018: 124.4, 2019: 123.4, 2020: 110.6, 2021: 111.6, 2022: 108.4,
}

# Figure 2, age-standardized incidence per 100,000 by species, 2006-2022
# (read from the yearly points). Used for each species' shape over time; the
# levels are rescaled so species totals match SPECIES_COUNTS and yearly totals
# match INCIDENCE.
SPECIES_TREND = {
    "E. coli": [69, 67, 70, 70, 63, 73, 80, 87, 81, 90, 80, 88, 80, 78, 72, 77, 67],
    "K. pneumoniae": [14.2, 15, 13.1, 14.6, 16, 17, 19, 20.3, 21, 22.2, 19.3, 19.5, 18.5, 17.3, 18.8, 11, 3],
    "K. oxytoca": [3.2, 4.6, 4.5, 3.6, 2.8, 3.8, 5.5, 5.0, 4.5, 5.1, 4.9, 5.3, 5.7, 6.3, 4.4, 4.7, 3.7],
    "P. aeruginosa": [3.0, 1.6, 1.9, 2.3, 6.0, 6.5, 7.1, 7.0, 7.1, 9.3, 8.7, 7.7, 8.2, 6.3, 7.8, 8.0, 7.5],
    "S. aureus": [47, 52, 42, 45, 41, 41, 47, 48, 54, 52, 55, 50, 50, 48, 44, 49, 48],
    "S. pneumoniae": [17.3, 18.2, 11.4, 7.6, 9.7, 12.7, 15.8, 11.2, 14.6, 17.4, 16.4, 14.6, 17.8, 12.4, 8.1, 7.2, 11.4],
    "E. faecalis": [13, 9.5, 10.1, 9.5, 10, 10.5, 12.5, 11.9, 9.9, 12.6, 11.1, 9.7, 11.5, 9.4, 11.3, 10.7, 10.3],
    "E. faecium": [5.2, 3.9, 6.6, 3.5, 5.2, 6.9, 7.2, 6.9, 6.6, 6.2, 6.8, 5.7, 5.8, 3.6, 4.7, 3.4, 4.8],
    "GAS": [7.6, 10.1, 7.3, 6.5, 6.4, 6.8, 8.7, 7.2, 9.9, 8.1, 10.5, 12.5, 9.4, 9.7, 8.6, 5.4, 7.5],
    "GBS": [6.9, 6.0, 6.1, 5.5, 6.5, 6.5, 6.6, 6.7, 7.2, 6.8, 5.9, 6.6, 7.1, 7.3, 6.4, 5.4, 6.4],
    "GCS": [1.4, 1.55, 1.15, 0.78, 0.88, 0.85, 1.75, 1.45, 1.3, 2.1, 1.7, 2.8, 2.5, 1.73, 1.57, 2.23, 1.13],
    "GGS": [2.0, 2.4, 2.7, 3.0, 2.5, 3.1, 3.0, 3.5, 3.3, 3.8, 2.4, 3.6, 3.3, 3.5, 2.2, 2.3, 1.5],
    "GDS": [1.44, 0.67, 0.48, 1.37, 1.18, 1.13, 0.69, 1.27, 1.0, 1.54, 0.98, 1.2, 0.79, 1.05, 0.96, 1.46, 0.94],
    "C. albicans": [0.55, 0.7, 0.15, 1.0, 4.5, 3.95, 2.6, 3.75, 4.7, 3.3, 3.7, 3.5, 3.0, 3.05, 1.8, 2.6, 3.05],
    "N. glabrata": [1.8, 2.05, 2.15, 1.85, 1.3, 2.1, 2.45, 1.65, 1.5, 1.6, 2.0, 1.7, 1.2, 1.2, 2.3, 1.8, 2.3],
    "Other Candida": [1.3, 1.35, 0.6, 0.9, 1.0, 1.15, 1.4, 1.35, 2.2, 2.05, 0.95, 1.2, 1.3, 1.0, 1.6, 1.25, 2.25],
}

# Population grew from about 1.0 to 1.7 million over the period (Results text).
POPULATION_RANGE = (1_000_000, 1_700_000)

# Supplementary Figure S3B, share of infections by acquisition (read):
# hospital-acquired, and hospital-acquired plus healthcare-associated.
HOSPITAL_ACQUIRED = {
    2006: .260, 2007: .245, 2008: .240, 2009: .245, 2010: .250, 2011: .250, 2012: .210,
    2013: .220, 2014: .210, 2015: .205, 2016: .200, 2017: .185, 2018: .180, 2019: .190,
    2020: .190, 2021: .175, 2022: .205,
}
HOSPITAL_OR_HEALTHCARE = {
    2006: .415, 2007: .385, 2008: .385, 2009: .390, 2010: .415, 2011: .420, 2012: .395,
    2013: .395, 2014: .385, 2015: .385, 2016: .385, 2017: .360, 2018: .365, 2019: .335,
    2020: .365, 2021: .340, 2022: .365,
}

# Figure 3A, median age in years per species (exact, printed on the figure).
MEDIAN_AGE = {
    "E. coli": 68, "N. glabrata": 66, "C. albicans": 62, "GAS": 52, "K. pneumoniae": 65,
    "Other Candida": 55, "GBS": 58, "GCS": 66.5, "E. faecium": 64.5, "S. pneumoniae": 53,
    "GDS": 71, "S. aureus": 62, "K. oxytoca": 67, "E. faecalis": 68, "GGS": 67,
    "P. aeruginosa": 68,
}

# Figure 6C, overall 30-day mortality per year in percent (read). The text
# quotes 14.4% overall; the yearly points average about 13%.
MORTALITY = {
    2006: 11.8, 2007: 15.1, 2008: 12.7, 2009: 14.4, 2010: 14.0, 2011: 13.5, 2012: 12.1,
    2013: 12.6, 2014: 14.4, 2015: 12.3, 2016: 12.8, 2017: 13.2, 2018: 12.9, 2019: 9.4,
    2020: 12.8, 2021: 13.1, 2022: 15.9,
}

# Relative 30-day mortality by species, percent. Figure 6C panels (read) for
# the six most common species, Candida from the Results text (34.4%), the rest
# assumed. Scaled each year so the overall rate matches MORTALITY.
SPECIES_MORTALITY = {
    "E. coli": 10, "S. aureus": 17, "K. pneumoniae": 13, "S. pneumoniae": 9,
    "E. faecalis": 16, "P. aeruginosa": 20, "C. albicans": 34.4, "N. glabrata": 34.4,
    "Other Candida": 34.4,
    # Assumed, not reported per species:
    "GAS": 10, "GBS": 8, "GCS": 12, "GDS": 15, "GGS": 12, "E. faecium": 25, "K. oxytoca": 12,
}

# Figure 3C, incidence per 100,000 within an age and sex stratum, 2006-2022
# (read from the yearly points; None where a point is hidden behind another).
# (pathogen, age group) -> {sex: rates}.
AGE_SEX_INCIDENCE = {
    ("S. aureus", "65+"): {
        "Male": [772, 824, 696, 707, 750, 555, 642, 642, 685, 688, 853, 674, 702, 718, 598, 614, 711],
        "Female": [347, 519, 321, 306, 254, 251, 354, 349, 394, 341, 273, 373, 373, 277, 277, 342, 415],
    },
    ("P. aeruginosa", "40-64"): {
        "Male": [7.0, None, 2.2, 10.6, 20.6, 20.2, 15.8, 28.9, 26.3, 31.7, 25.9, 21.9, 37.8, 19.5, 21.0, 20.8, 22.8],
        "Female": [None, 9.5, None, 2.3, 11.0, 8.6, 16.7, 16.2, 11.8, 11.7, 13.3, 13.1, 3.7, 14.4, 14.2, 15.8, 10.5],
    },
    ("E. faecalis", "40-64"): {
        "Male": [23.4, 22.5, 19.7, 27.4, 22.7, 38.3, 47.3, 29.0, 32.1, 31.7, 44.3, 34.7, 25.2, 17.8, 33.4, 24.3, 16.7],
        "Female": [16.9, 9.4, 18.4, 24.7, 17.5, 19.3, 20.7, 18.3, 27.6, 19.4, 17.1, 7.5, 20.2, 9.0, 10.7, 21.1, None],
    },
    ("E. coli", "18-39"): {
        "Male": [11.5, 10.6, 17.1, 18.6, 16.4, 20.6, 28.1, 29.1, 11.5, 26.2, 25.5, 25.9, 31.3, 31.0, 18.2, 16.0, 17.5],
        "Female": [64.5, 94.4, 73.4, 105.5, 82.5, 110.6, 107.8, 126.6, 101.8, 91.4, 94.5, 122.6, 82.5, 113.3, 110.9,
                   119.1, 89.3],
    },
}

# Figure 6C, 30-day mortality in percent per year for the six most common
# species (read from the yearly points; None where no point is shown). The
# printed regressions: E. coli beta -0.00715, S. aureus -0.085, K. pneumoniae
# 0.111, S. pneumoniae -0.223, E. faecalis -0.323, P. aeruginosa -0.284.
SPECIES_MORTALITY_TREND = {
    "E. coli": [8.8, 13.5, 9.5, 9.0, 10.5, 12.4, 9.6, 9.5, 11.6, 9.0, 9.1, 10.1, 9.9, 6.6, 8.9, 10.9, 14.1],
    "S. aureus": [17.1, 17.0, 14.2, 21.8, 16.8, 18.9, 15.7, 18.8, 19.9, 18.0, 17.7, 17.0, 16.4, 12.6, 14.7, 15.9, 19.6],
    "K. pneumoniae": [10.6, 18.7, 10.8, 10.4, 17.0, 9.2, 10.3, 9.0, 13.1, 18.1, 12.3, 15.0, 11.7, 11.3, 17.1, 10.9, 16.6],
    "S. pneumoniae": [5.3, 9.0, 17.7, 11.3, 12.8, 8.6, 7.4, 8.2, 8.8, 7.3, 10.5, 9.8, 7.5, 6.7, 9.7, 9.1, 4.3],
    "E. faecalis": [16.1, 20.0, 21.7, 23.9, 17.5, 9.1, 18.5, 14.7, 17.2, 11.3, 11.8, 15.3, 16.8, 11.1, 20.2, 17.4, 11.3],
    "P. aeruginosa": [19.9, None, None, 23.0, 21.9, 18.9, 23.2, 23.8, 17.5, 7.5, 22.8, 27.2, None, 13.0, 22.8, 20.6, None],
}

# Figure 6A, patients by antimicrobial treatment category on each day from the
# day before the positive culture (-1) to day 15, 2011-2022 (read from the bar
# segments; the flows between days are not read).
TREATMENT_CATEGORIES = ["No antimicrobials", "Ineffective only", "Other effective",
                        "First-line", "Multiple effective"]
# Not used for now; kept in case it comes back.
# TREATMENT_DAYS = list(range(-1, 16))
TREATMENT_BY_DAY = {  # day -> patients per category, in TREATMENT_CATEGORIES order
    -1: [13433, 1207, 260, 280, 60], 0: [2976, 3680, 3901, 4665, 2914],
    1: [462, 1911, 4383, 5127, 4324], 2: [221, 1046, 4404, 4947, 5027],
    3: [161, 724, 4967, 4987, 3901], 4: [161, 704, 5389, 5008, 2332],
    5: [161, 643, 5189, 4686, 1709], 6: [161, 643, 4807, 4183, 1407],
    7: [161, 643, 4344, 3700, 1327], 8: [161, 523, 4102, 3359, 1126],
    9: [161, 462, 3761, 2996, 986], 10: [161, 503, 3338, 2735, 885],
    11: [121, 543, 3036, 2534, 764], 12: [121, 502, 2856, 2293, 683],
    13: [161, 503, 2533, 2112, 664], 14: [101, 462, 2253, 1810, 603],
    15: [0, 483, 2132, 1588, 503],
}

# Figure 6B, percent of patients by treatment in the first 72 hours, per
# pathogen group (read): effective first-line, inappropriate because of
# resistance to the first-line drug, and inappropriate, none or not first-line.
TREATMENT_72H_OUTCOMES = ["Effective first-line", "Resistant to first-line", "Other inappropriate or none"]
TREATMENT_72H = {
    "S. pneumoniae": [93.2, 1.0, 5.8], "S. aureus": [84.6, 0.3, 15.1],
    "P. aeruginosa": [88.7, 2.5, 8.8], "Klebsiella": [61.8, 4.3, 33.9],
    "E. faecium": [76.2, 6.0, 17.8], "E. faecalis": [74.3, 0.2, 25.5],
    "E. coli": [66.7, 9.9, 23.4], "Fungi": [67.1, 2.6, 30.3],
    "Beta-haemolytic streptococci": [66.2, 0.8, 33.0],
}
