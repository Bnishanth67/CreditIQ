# Data dictionary

All tables are synthetic. IDs are integer keys. Monetary amounts are nominal USD. Timestamps are timezone-naive UTC. Static borrower, project and contractor classifications are treated as known at origination.

| Table | Grain | Fields |
| --- | --- | --- |
| borrowers | Subcontractor | borrower_id, trade |
| contractors | General contractor | gc_id, segment |
| projects | Construction project | project_id, gc_id |
| applications | Application and simulated origination | application_id, borrower_id, project_id, applied_at, principal |
| transactions | Observed item in an application's cash ledger | application_id, event_at, available_at, amount (signed) |
| repayments | Full principal settlement | application_id, event_at, available_at, amount (principal) |
| loan_month | Loan × month-end | application_id, principal, applied_at, month_end, asof, mob, balance, state |

Application cash ledgers are specific to the application. Repeated borrowers or projects do not share ledger rows. All applications are funded in the simulation. Repayment is a single full settlement or an outstanding balance. Interest, fees, recoveries and partial payments are outside the generator.

## Derived fields

| Field | Definition |
| --- | --- |
| observations | Number of transactions in the 90-day lookback visible at application time |
| inflow_ratio | Visible positive cash divided by requested principal |
| cost_ratio | Absolute visible negative cash divided by the greater of visible positive cash and $1 |
| bad | 1 if principal was unpaid at the end of day 90, 0 otherwise, null before label availability |
| label_at | Application date plus 94 days. Allows for up to four days of feed lag |
| mob | Calendar months from origination month, starting at zero |
| asof | Midnight after month-end. Portfolio balances use postings strictly before that timestamp |
| balance | Principal minus posted repayments, floored at zero |
| state | Paid, Current, 1–29, 30–59 or 60+ days past the 60-day due date |

Event time records when a transaction or settlement occurred. Availability records when the system could see it. The outcome is defined on event time, with a feed-lag allowance. The collected-cash forecast and month-end reporting use availability time.
