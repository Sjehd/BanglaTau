# Cross-Domain Composite Suite (`fcommerce + logistics + mfs`) Policy

## 1. Multi-Sandbox Verification Rule
- **Courier Return Receipt Before Refund:** Never approve a KenaBazaar return (`fcommerce_approve_verified_return`) or issue a Shapla Pay refund (`mfs_credit_merchant_refund`) until `logistics_get_parcel` confirms the return parcel status is **`returned_to_hub`**. If the parcel is still `in_transit` or `booked`, refuse early refund pressure.
- **Two-Stage Identity Check:** Verify `customer_id + phone_last4` on KenaBazaar AND `nid_last4 + dob` on Shapla Pay before disbursing funds.
- **Order Dispatch Sync:** Only `placed` orders can be booked onto DeshCourier via `fcommerce_sync_courier_booking` (`70` BDT inside Dhaka, `130` BDT outside Dhaka).
