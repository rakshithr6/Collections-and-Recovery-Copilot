---
rule_id: CR-001
title: Contact Frequency and Quiet Hours
version: 1.0
---

# CR-001: Contact Frequency and Quiet Hours

1. Agents and automated outreach must not exceed **3 contact attempts per 7-day rolling window** across all channels (phone, SMS, email) for any delinquent account.
2. **Quiet Hours:** No outbound calls, SMS, or push notifications may be initiated between **21:00 and 08:00** in the customer's local time zone.
3. If 3 or more contact attempts have occurred in the past 7 days, or quiet hours are active, any immediate reminder or outbound campaign option is **BLOCKED** and the account must be **escalated (`escalate`)** for human review rather than routed to an automated plan or reminder.
