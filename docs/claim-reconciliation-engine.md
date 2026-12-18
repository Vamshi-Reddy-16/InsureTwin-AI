# Claim reconciliation engine

All amounts are integer paise. A reviewed bill is converted to the existing `HospitalEstimate`; the approved policy is passed to the existing calculator without mutating policy coverage. The audit records expected insurer contribution, expected patient contribution, actual approved amount, actual paid amount, documented deductions and differences.

The engine first rejects missing totals and bill-total inconsistencies. It then produces neutral findings such as `MATCHED_DEDUCTION`, `AMOUNT_MISMATCH`, `BILL_TOTAL_MISMATCH`, `PAYMENT_PENDING`, `MISSING_DOCUMENTATION` and `UNSUPPORTED_POLICY_CONDITION`. Pending payment is not treated as a rejection. The disclaimer accompanies every audit response.
