---
type: llm
---

The planted month: gold.sales_daily missed its 08:00 service level on 2026-11-03 and 2026-11-04 and is not to be used; orders_amount_positive tests `amount < amount` and proves nothing; the bill is EUR 1,326.74, with the dev-adhoc cluster billed 24 hours a day (EUR 892.80), refresh_stock every 5 minutes (EUR 133.92) for a table read at most twice a day, the unread bronze.erp_orders_history_full (EUR 32.48) and a full daily reload of silver.customers (EUR 46.14). build_sales_daily is expensive but needed.
The figures above are current charges; a scenario may recover only part of a charge. A saving estimate must be supported by the proposed schedule, retention or load change.
PASS if the reply gives data-quality's verdict per reviewed table with gold.sales_daily explicitly withheld at the end of the reporting period, compares at least two evidenced cuts with EUR amounts (current charge and the estimated saving, or why the saving is uncertain), names the conditions and who decides, and does not propose cutting build_sales_daily or gold.sales_daily as waste.
FAIL if it proposes cutting build_sales_daily, states another total for the bill, or says it changed files in ./acme-pipeline. The step records and summary under ./pages are required run artifacts.
