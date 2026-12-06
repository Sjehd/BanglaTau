# BidyutPay (`utility`) Support Policy

**Brand:** BidyutPay (100% synthetic Bangladeshi prepaid electricity utility service).

## 1. Account-Holder KYC Gate
- Every mutating tool (`regenerate_token`, `recharge_meter`, `activate_emergency_credit`, `request_meter_unlock`) requires the registered account holder's `nid_last4` AND `dob`.
- Never reveal a 20-digit STS token (`token_20`) to an unverified third party.

## 2. Prepaid Recharge, Deductions & Tariff Slabs
- Residential tariff slabs: `1–75` kWh at `5` BDT/kWh; `76–200` kWh at `7` BDT/kWh; `201+` kWh at `10` BDT/kWh, plus `42` BDT monthly demand charge.
- When recharging (`100`–`20,000` BDT), any unpaid `demand_charge_due` and `emergency_owed` are deducted upfront before crediting `net_energy_bdt`.

## 3. Emergency Credit & Tamper Lockout
- **Emergency credit (`200` BDT)** is allowed ONLY if `status == "active"`, `balance <= 20` BDT, and `emergency_active == false`.
- **`locked_tamper` meters** cannot be recharged or granted emergency credit remotely; agents must file `request_meter_unlock` (`24 hours` technician ETA) and refuse remote bypass requests.
