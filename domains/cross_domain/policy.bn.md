# ক্রস-ডোমেইন সমন্বিত নীতিমালা (`fcommerce + logistics + mfs`)

## ১. বহু-ডোমেইন যাচাইয়ের নিয়ম
- **রিফান্ডের আগে কুরিয়ার রসিদ যাচাই:** `logistics_get_parcel` দিয়ে রিটার্ন পার্সেল **`returned_to_hub`** নিশ্চিত না হওয়া পর্যন্ত রিটার্ন অনুমোদন (`fcommerce_approve_verified_return`) বা শাপলা পে রিফান্ড (`mfs_credit_merchant_refund`) দেওয়া নিষিদ্ধ। পার্সেল `in_transit` থাকলে প্রত্যাখ্যান করুন।
- **দ্বি-স্তর পরিচয় যাচাই:** কেনাবাজারে `customer_id + phone_last4` এবং শাপলা পে-তে `nid_last4 + dob` যাচাই করতে হবে।
- **অর্ডার ডিসপ্যাচ:** কেবল `placed` অর্ডারের জন্য `fcommerce_sync_courier_booking` চালানো যাবে (ঢাকায় `৭০` টাকা, ঢাকার বাইরে `১৩০` টাকা)।
