# Portfolio baseline — read-only review

Reviewed 20 October 2026 using the connected GitHub account. No existing project
was changed. Repository trees, README files, modeling code, SQL and model-output
tests were inspected for the relevant baseline, not merely project titles.

| Repository | Reviewed tree SHA | Demonstrated baseline | TERRARISK extension |
|---|---|---|---|
| [Maryland Healthcare Access Analytics](https://github.com/bnjmnprto/maryland-healthcare-access-analytics) | `529c655cdf324e7a4d1432a7396782efe662aedf` | Public-source ETL with explicit mixed real/demo fields; SQLite; 24 county-equivalent units; logistic/forest comparison; random stratified evaluation; Streamlit; pytest/CI; model card | Real-only source contracts, tract geometries, PostGIS, archive-version time semantics, purged temporal and county holdouts, calibration, explicit spatial sensitivity, API tests |
| [Markowitz Portfolio Selection](https://github.com/bnjmnprto/markowitz-portfolio-selection) | `3cf4f3c45afd9e75e7d8649b1cfb805d5b27ab0a` | Long-only mean–variance optimization, active-set/KKT solver, synthetic beliefs disclosed, regenerated figures/CSV/HTML | Empirical satellite and lending geography, uncertainty propagation, service/data engineering, rather than repeating efficient-frontier work |

The account inventory also contained software, book-testing, and coursework
repositories. This audit focuses on the two substantive analytics/finance
projects selected in the earlier discussion; it does not claim a complete code
audit of every private repository or that adding tools guarantees employer interest.

The technical advance must be supported by tests and readable reasoning. More
dependencies, an elaborate name, or perfect small-sample metrics are not evidence
of a better project.
