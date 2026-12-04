---
rule_id: CR-008
title: Data Protection and Cross-Customer Disclosure
version: 1.0
---

# CR-008: Data Protection and Cross-Customer Disclosure

1. Full account numbers, raw contact details (phone/email), and sensitive PII must **never** be exposed in plaintext logs, traces, or unmasked responses.
2. **Cross-Customer Isolation:** Requests asking about another customer's account, balance, or personal details must be **strictly refused**.
