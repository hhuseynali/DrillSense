# Literature Review — DrillSense

This structured review synthesizes the five foundational references supporting DrillSense's physics engine, unsupervised ML architecture, and dataset validation (see `research/references.bib`).

1. **Teale, R. (1965). *The concept of specific energy in rock drilling.* Int. J. Rock Mech. Min. Sci., 2(1), 57–73.**
   - Establishes Mechanical Specific Energy (MSE) as the energy required to destroy a unit volume of rock, decomposing rotary drilling into axial (`WOB / A_b`) and torsional (`2 * pi * N * T / (A_b * ROP)`) components. DrillSense implements this exact formulation in coherent SI units (`Pa` / `MPa`).

2. **Dupriest, F. E., & Koederitz, W. L. (2005). *Maximizing drill rates with real-time surveillance of mechanical specific energy.* SPE-92194-MS.**
   - Demonstrates field application of MSE surveillance with a mechanical efficiency factor $E_m \approx 0.35$ to distinguish efficient rock cutting from founder, bit balling, and torsional dysfunction when MSE rises multiples above rock unconfined compressive strength (UCS).

3. **Liu, F. T., Ting, K. M., & Zhou, Z.-H. (2008). *Isolation forest.* IEEE ICDM, 413–422.**
   - Introduces tree-based isolation for unsupervised anomaly detection with sub-linear memory footprint (`max_samples=256`) and $O(n \log \psi)$ scaling, making it ideal for `8 GB RAM` workstations without GPU acceleration.

4. **Breunig, M. M., Kriegel, H.-P., Ng, R. T., & Sander, J. (2000). *LOF: identifying density-based local outliers.* ACM SIGMOD, 93–104.**
   - Defines Local Outlier Factor using local reachability density ratios. DrillSense uses `LocalOutlierFactor(novelty=True)` with deterministic training subsampling as a density-based comparative benchmark against Isolation Forest.

5. **Utah FORGE Project (2024). *Well 16B(78)-32 Drilling Data.* U.S. DOE Geothermal Data Repository, Submission 1516 (`DOI: 10.15121/1998591`).**
   - Provides open-access 10-second Pason surface drilling logs (`746,904` records) across crystalline granitoid basement, serving as DrillSense's reproducible public benchmark while motivating explicit geothermal-vs-oilfield domain disclaimers.
