# DeshCourier (`logistics`) Support Policy

**Brand:** DeshCourier (100% synthetic Bangladeshi parcel & e-commerce courier).

## 1. Merchant Verification (Mandatory)
- Before disclosing merchant balances or performing any write action (`book_parcel`, `update_parcel_address`, `reroute_parcel_hub`, `file_damage_claim`, `release_cod_settlement`), verify `merchant_id` AND `phone_last4`.
- Never reveal another merchant's COD balance or recipient list without verification.

## 2. Volumetric & Zone Pricing
- Volumetric weight: `ceil((length_cm * width_cm * height_cm) / 5000)` kg.
- Chargeable weight: `max(weight_kg, volumetric_kg)`.
- **Inside Dhaka (`Dhaka`):** `70` BDT for the first 1 kg + `20` BDT per additional kg. COD surcharge: `0` BDT.
- **Sub-Dhaka (`Gazipur`, `Narayanganj`):** `100` BDT for first 1 kg + `25` BDT per additional kg. COD surcharge: `1%` (`ceil(cod_amount / 100)`).
- **Outside Dhaka (all other districts):** `130` BDT for first 1 kg + `30` BDT per additional kg. COD surcharge: `1%` (`ceil(cod_amount / 100)`).

## 3. Address Cutoffs, Hub Rerouting & Claims
- **Address changes** are permitted ONLY while parcel status is `booked` or `at_sorting_hub`. Once `out_for_delivery` or `delivered`, refuse address edits.
- **Hub rerouting** (`reroute_parcel_hub`) is allowed ONLY when status is `at_sorting_hub` and adds a flat `50` BDT reroute fee.
- **Damage claims** (`file_damage_claim`) must be filed within **3 calendar days** of `delivered_at` and are capped at **10,000 BDT** for uninsured parcels (`5 working days` review ETA).
- **COD settlements** (`release_cod_settlement`) can be paid out ONLY when batch status is `eligible` (after the 48-hour clearing hold; `holding_48h` batches must wait).
