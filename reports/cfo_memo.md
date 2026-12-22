# CFO Decision Memo — Zippto Night Owl & Free-Delivery Experiment

**To:** Chief Financial Officer, Zippto  
**From:** Senior Data Analyst, Zippto Intelligence  
**Date:** December 2026  
**Subject:** Discontinue Blanket Free Night Delivery; Restructure Night Owl Store Footprint

---

## Decision

**1. End the blanket free-delivery promotion for Night Owl (00:00–04:00 IST) immediately.**  
**2. Keep Night Owl operating in Bengaluru and Mumbai, but consolidate night-enabled dark stores in Hyderabad and Gurugram (from 4 to 2 hubs/city) and introduce a ₹499 minimum order threshold for free delivery.**

---

## Three Pieces of Evidence

1. **Free delivery's volume lift decayed to zero by Week 16 while destroying unit margin.**  
   Across all 42,000 assigned users, `free_delivery` generated `+14.85%` more night orders/user overall (`0.7467` vs `0.6501`, `p = 1.66e-10`), but weekly lift collapsed from **+36.57%** in Week 9 to **+7.47%** in Week 15 (`p = 0.062`) and **-0.03%** in Week 16 (`p = 0.994`), decaying at **-4.26 pp/week** (`p = 0.0022`). Because AOV did not budge (`₹475.54` vs `₹474.54`, `p = 0.71`), waiving the ₹25 delivery fee worsened Night Contribution Margin by **-₹24.60/order** (`-₹32.91` vs `-₹8.31`, `p < 1e-298`).

2. **Night Owl lost ₹6.32 Lakh (-₹21.52/order) over 8 weeks, driven by fixed store-night overhead in low-volume cities.**  
   While daytime orders generate **+₹97.17/order** (`₹1.40 Cr` total CM), night orders lose **-₹21.52/order** (`-₹6,31,513` total CM across 29,343 orders) due to `₹2,300/store-night` fixed costs (`₹20,60,800` across 896 store-nights) and `₹58/order` night rider payouts. **Hyderabad (-₹52.14/order)** and **Gurugram (-₹50.65/order)** account for **85% of total night losses**, whereas **Bengaluru (-₹1.77/order)** and **Mumbai (-₹9.41/order)** are near breakeven.

3. **Core Night Owl product-market fit is strong without subsidies.**  
   Night delivery outperforms daytime on SLA (**80.31% vs 66.58% on-time**) and drives **85.72% customer repeat rate** (`7,687` of `8,968` night buyers placed ≥2 orders), with **83.26%** repeat rate even in the unsubsidized `control` group. Demand is sticky; the margin gap is structural (basket size and fixed store density), not a lack of customer retention.

---

## Key Risks & Mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| **Customer churn when free delivery ends** | Moderate (control repeat rate is already 83.26%) | Replace blanket free delivery with a **₹499 MOV free-delivery tier** to protect high-AOV orders while lifting basket size. |
| **SLA drop from consolidating Hyderabad/Gurugram night stores** | Medium (longer rider distances) | Monitor on-time % (currently 80.3% at night) weekly; keep 2 centrally located hubs per city rather than closing the cities entirely. |
| **Elevated night refund rate (2.72% vs 1.81% day)** | ₹3.79 Lakh night GMV refunded in 8 weeks | Audit top refunded SKUs/stores during 00:00–04:00 IST (picking accuracy & cold-chain checks). |
