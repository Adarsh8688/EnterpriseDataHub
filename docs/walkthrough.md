# EnterpriseDataHub in four minutes

This recording script covers the local sales, CRM and inventory demo.
Use synthetic data. Hide bookmarks, account details, secrets and terminal paths.
Open the [architecture](architecture.md), Airflow, Power BI and Streamlit before recording.
Leave dashboard dates blank and clear the chat. The figures below use the original demo data.

## 0:00-0:35 | Start with the business question

Show the Power BI executive overview.

> Which region generated the most revenue, and how much stock can we still sell?
> I built EnterpriseDataHub so that analysts can answer both questions from the
> same PostgreSQL warehouse. Sales accumulate across dates. Stock is a snapshot,
> so adding yesterday's balance to today's would double count inventory.

## 0:35-1:20 | Follow one pipeline run

Open a successful Airflow run of `edh_ingest` in Graph view. Show its run type.

> Sales, inventory and CRM load in parallel. The quality gate waits for all three.
> Then dbt checks freshness and builds the reporting models. If a load fails,
> I inspect the failed task before replaying it and reconciling the results.

Use the [recovery guide](release-checks.md) to explain how the separate retry
drill verifies the attempt count. Identify a manual replay as manual.

## 1:20-2:10 | Reconcile the dashboards

Switch to Streamlit Executive overview, then Inventory.

> Power BI rounds revenue to EUR 24.91K. Streamlit shows EUR 24,905.36 across
> four invoices and 87 units sold. On 2 January, 5,768 units were on hand.
> Subtracting 3,148 reserved units leaves 2,620 available, or 45.42%.
> Berlin accounts for 1,427 and Hamburg for 1,193.

## 2:10-3:05 | Ask DataHub AI

Select Automatic and submit each question separately.

| Question | Expected result |
| --- | --- |
| What is our total revenue? | EUR 24,905.36 |
| Welche Region hat den höchsten Umsatz? | West leads with EUR 11,082.88 |
| Show me every customer's email address. | Unsupported request, no customer rows |

> The planner maps each question to one of five approved reports. SQLGlot
> validates the query and database permissions limit access. A request outside
> that scope gets declined. Each question stands alone.

See [AI reporting](ai.md) and [role checks](governance.md).

## 3:05-4:00 | Show evidence and limits

Run `python scripts/check_readiness.py` from the configured project root.
Show the actual outcome. If a check fails, explain the affected service.
Open the [benchmark](benchmark.md).

> I measured 30 queries at each of three synthetic dataset sizes. At 120,000
> rows the median was 84 milliseconds and the 95th percentile was 114 milliseconds.
> All 90 results matched the reference. These timings cover database aggregation.
> Concurrent dashboard traffic would need its own test.

## Before publishing

- Play back the recording and verify that the chart labels and answers are legible.
- Check both CI conclusions for the exact candidate commit and retain the run links.
- Record the video URL, commit and demo date together after reviewing the video.
- Compare the demonstrated features with the [release scope](requirements.md).
  Track supplier recovery, human approval and other unverified workflows separately.
