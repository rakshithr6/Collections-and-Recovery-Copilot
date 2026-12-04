---
rule_id: CR-002
title: Do-Not-Call and Channel Consent
version: 1.0
---

# CR-002: Do-Not-Call and Channel Consent

1. Accounts flagged with `do_not_call: true` must **never** receive outbound phone calls or standard phone-based reminder outreach.
2. Outreach must respect the customer's `preferred_channel` when specified (e.g., `email` only).
3. Breaching a Do-Not-Call flag is a regulatory violation; phone-channel treatment must be **BLOCKED**.
