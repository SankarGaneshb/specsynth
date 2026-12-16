# TNG-DISC-01 — JWST Observing Feasibility & Verification Note

> **Status:** Scientific Validation & Feasibility Note (Issue #50)
> **Target:** `TNG-DISC-01` (Illustrative synthetic Little Red Dot scenario; not an observed astronomical source)
> **Authoritative Redshift:** $z = 6.85$ (Catalogue / #5); **Review Discrepancy:** $z = 7.20$

---

## 1. Line-Coverage Verification (NIRSpec & MIRI/MRS)

**Primary STScI Mode Wavelength Ranges [Verified]:**
- **NIRSpec G395H / F290LP** ($R \sim 2,700$): Nominal coverage **2.87 – 5.27 $\mu\mathrm{m}$** (STScI JDox: *NIRSpec Dispersers and Filters*). Note: in MOS/FS/IFU configurations, the physical gap between NRS1 and NRS2 detectors falls near $\sim 3.7$–$3.8\ \mu\mathrm{m}$ depending on slit/shutter position.
- **NIRSpec PRISM / CLEAR** ($R \approx 30$–$300$): Nominal coverage **0.60 – 5.30 $\mu\mathrm{m}$** (STScI JDox: *NIRSpec Dispersers and Filters*).
- **MIRI MRS** ($R \sim 1,500$–$3,500$): Nominal coverage **4.90 – 27.90 $\mu\mathrm{m}$** across Channels 1–4; Channel 1 SHORT covers $\sim 4.90$–$5.74\ \mu\mathrm{m}$ (STScI JDox: *MIRI Medium Resolution Spectroscopy*).

### Computed Observed-Frame Line Wavelengths

| Emission Line | $\lambda_{\mathrm{rest}}$ ($\mathrm{\AA}$) | $\lambda_{\mathrm{obs}}$ at $z=6.85$ ($\mu\mathrm{m}$) | G395H/F290LP ($z=6.85$) | PRISM/CLEAR ($z=6.85$) | $\lambda_{\mathrm{obs}}$ at $z=7.20$ ($\mu\mathrm{m}$) | G395H/F290LP ($z=7.20$) | MIRI MRS Ch1 ($z=7.20$) |
|---|---|---|---|---|---|---|---|
| $\mathrm{Ly}\alpha$ | 1215.67 | 0.9543 | Out of band ($< 2.87\ \mu\mathrm{m}$) | **Covered** | 0.9968 | Out of band | Out of band |
| $\mathrm{H}\beta$ | 4861.33 | 3.8161 | **Covered** (check NRS1/NRS2 gap) | **Covered** | 3.9863 | **Covered** | Out of band |
| $[\mathrm{O\,III}]\ \lambda 5007$ | 5006.84 | 3.9304 | **Covered** | **Covered** | 4.1056 | **Covered** | Out of band |
| $\mathrm{H}\alpha$ | 6562.80 | 5.1518 | **Covered** (near $5.27\ \mu\mathrm{m}$ edge) | **Covered** | 5.3815 | **NOT COVERED** ($> 5.27\ \mu\mathrm{m}$) | **In wavelength range** (sensitivity unresolved) |

- **Critical Resolution:** At $z = 7.20$, $\mathrm{H}\alpha$ lies at $5.3815\ \mu\mathrm{m}$, beyond the $5.27\ \mu\mathrm{m}$ long-wavelength cutoff of NIRSpec G395H/F290LP and beyond the $5.30\ \mu\mathrm{m}$ cutoff of PRISM/CLEAR. G395H/F290LP **must not** be claimed to cover $\mathrm{H}\alpha$ at $z = 7.20$. At the catalogue-confirmed $z = 6.85$, $\mathrm{H}\alpha$ lies at $5.1518\ \mu\mathrm{m}$, within G395H/F290LP ($2.87$–$5.27\ \mu\mathrm{m}$), though close to the long-wavelength edge where throughput drops.
- **MIRI/MRS at $z = 7.20$:** Marked **unresolved** for feasibility. While Channel 1 SHORT covers $5.3815\ \mu\mathrm{m}$, MIRI/MRS point-source sensitivity at $m_{\mathrm{F444W}} \approx 25.04\ \mathrm{AB\ mag}$ is substantially shallower than NIRSpec and has not been verified with STScI Pandeia ETC.

---

## 2. Target Acquisition Method (WATA vs. MSATA)

Per STScI JDox (*NIRSpec Target Acquisition*):
- **WATA (Wide Aperture Target Acquisition):** Uses a single compact source (either the science target itself or an offset reference star) centered in the $1.6'' \times 1.6''$ **S1600A1** aperture. Corrects **pointing/translation offsets only** (no roll correction). Appropriate for **Fixed Slit (FS)**, **IFU**, and **BOTS** modes. Does **not** require a generic "$V < 20\ \mathrm{mag}$ star within $2\ \mathrm{arcmin}$" unless using a separate offset star, and NIRSpec TA uses NIRSpec filters (`F110W`, `F140X`, `CLEAR`), not Johnson $V$ magnitude.
- **MSATA (Micro-Shutter Assembly Target Acquisition):** Observes **5–8 reference stars** simultaneously through open MSA shutters to correct **both pointing and spacecraft roll**. Primary method for **MOS** mode; requires Gaia-aligned reference stars with predicted fluxes in NIRSpec TA filters (`F110W`, `F140X`, `CLEAR`) and roll offsets $\lesssim 1'$.
- **MIRI MRS Target Acquisition (if MIRI MRS were selected):** Uses a small-angle maneuver via the **MIRI Imager** channel with `F560W`, `F1000W`, `F1500W`, or `FND` (STScI JDox: *MIRI Target Acquisition*).

---

## 3. Coordinates & Target Visibility

- **Coordinates [Assumed synthetic GOODS-S projection]:** $\mathrm{RA} = 53.169^\circ$ ($03^{\mathrm{h}}32^{\mathrm{m}}40.56^{\mathrm{s}}$), $\mathrm{Dec} = -27.801^\circ$ ($-27^\circ48'03.6''$), ICRS J2000.
- **Ecliptic Coordinates [Computed via `astropy.coordinates.BarycentricTrueEcliptic`]:** $\lambda = 41.1876^\circ$, $\beta = -45.1982^\circ$.
- **Visibility Constraints [Verified JDox rule / Unresolved exact dates]:**
  - JWST Field of Regard requires solar elongation $85^\circ \le \theta_\odot \le 135^\circ$.
  - Per STScI JDox (*JWST Target Observability*), targets with $|\beta| < 45^\circ$ have two visibility windows per year ($\ge 50$ days each), while targets with $45^\circ \le |\beta| \le 85^\circ$ transition into **one continuous visibility period per year**. Because $|\beta| = 45.20^\circ$ sits right above the $45^\circ$ boundary, the previously hardcoded UI claim of `"2 operational windows: Oct 20 - Jan 25 & May 25 - Aug 28 (~190 days/yr)"` is **unverified** and has been removed from the UI in favor of directing users to the official STScI JWST General Target Visibility Tool (`jwst_gtvt`) / APT.

---

## 4. Sensitivity & Exposure Time Calculator (ETC) Status

- **Photometric Depth Basis [Assumed]:** Existing UI uncertainties use simplified 10 ks NIRCam point-source $5\sigma$ limits (`F090W`–`F444W`).
- **Spectroscopic Sensitivity (NIRSpec G395H / PRISM & MIRI MRS) [Unresolved]:** The $9000\ \mathrm{s}$ ($2.5\ \mathrm{hr}$) G395H/F290LP exposure time in the synthetic record is an illustrative placeholder and has **not** been validated with STScI Pandeia ETC for line flux SNR on `TNG-DISC-01`.
