# Phase 6.1 — Analyst access

The future analyst can report monthly sales by region and daily stock by
warehouse. The two existing dbt marts exclude invoice lines, individual
customers, raw payloads and quarantine records. Product rankings are outside
this scope. Never sum stock over dates or assume a month is a single day.

Migration 0012 creates a non-login group. No application is assigned the
group yet. Existing marts receive SELECT immediately. Fresh installations
get the grants on dbt build. Run scripts/verify_ai.sql as the migration
administrator after materialization. It switches role for one read-only
transaction and checks effective access, including column grants.

The group alone is not a SQL sandbox. Before connecting any model, enforce
an allowlist of relations, columns and operations, bounded results and a
statement timeout. Use a separate restricted runtime identity. Never give
the model administrative database credentials.

For rollback restore the prior dbt configuration and application alongside
the downgrade to 0011. No business tables are dropped by this migration.

## Phase 6.2 — Reviewed SQL reports

The validator accepts five fixed query shapes defined in sql_policy.py.
They cover total revenue, regional rankings, monthly sales, stock per
warehouse and daily available units. Stock stays separated by snapshot date.
The initial policy accepts case changes and repeated whitespace, plus an
optional trailing LIMIT from 1 to 100. It rejects semicolons and comments.

Example input

    SELECT SUM(revenue_eur) AS revenue_eur FROM gold.monthly_sales

SQLGlot parses PostgreSQL syntax. The policy compares the complete tree and
template text. Only the canonical Report.sql is suitable for the future
executor. Never execute candidate text or use a fallback on rejection.
The current module makes no connections and exposes no HTTP endpoint.
The row cap does not bound scan cost. Retain the restricted role, read-only
transaction and statement timeout when adding the runtime.

Run tests/test_sql_policy.py with pytest. After dbt, Foundation executes the
fixed fixtures in tests/ai_reports_demo.py as hub_ai_reader on synthetic data.
This is a CI harness only. Never feed model output to psql.

## Phase 6.3 — Business metadata catalogue

Run python -m enterprise_datahub.catalogue to inspect five report descriptions,
their data sources, row grain, field meanings, units and interpretation rules.
The selector receives metadata only. Pass an exact name and optional integer
limit to resolve(). The SQL policy owns the query text and validates it again.
There is no model connection or database execution in this module.

For latest available stock, use stock_trend with limit 1. A single row from
warehouse_stock would describe only one warehouse. For daily sales or product
rankings, report the request as unsupported. These marts lack that detail.

Run pytest tests/test_catalogue.py tests/test_sql_policy.py for contract tests.
The existing Foundation post-dbt check now resolves every catalogue entry
before running its approved SQL as hub_ai_reader on the demo warehouse.

## Phase 6.4 — Offline report planning

Install the ai extra or use the Compose tests image. The API and ingestion
images do not need LangGraph. No database credential or model key is needed
for the planner. Keep external tracing disabled for private questions.

    python -m enterprise_datahub.planner "What is total revenue?"
    python -m enterprise_datahub.planner stock_trend --limit 1

The graph matches an exact catalogue example or report ID, ignoring case,
extra whitespace and a final question mark. It rejects missing or ambiguous
matches. The policy validates the selected report and row cap before the
graph returns SQL, grain and business interpretation rules. Each invocation
starts fresh. Unsupported questions and invalid inputs return no report
and the CLI exits with code 2. Arbitrary natural language is a later milestone.

Only the existing CI demo executes reviewed fixtures in PostgreSQL. It now
routes all five example questions through the graph and checks report identity.
A plan is a preview, not a database result. Do not send CLI output to psql.

## Phase 6.5 — English and German report selection

The offline classifier compares a question with curated examples using
binary term frequencies and inverse document frequency (IDF). It removes
common filler words, normalises Unicode and requires every remaining term
to occur in the same example. A full catalogue question or ID still works.
For eligible examples cosine similarity reduces to the ratio of vector
lengths. The minimum score of 0.87 and separation of 0.08 are conservative
design choices, not measured accuracy or confidence probabilities.

    python -m enterprise_datahub.planner "Wie hoch ist unser Gesamtumsatz?"
    python -m enterprise_datahub.planner "Show me revenue by region" --limit 3
    python -m enterprise_datahub.planner "Bitte zeige mir den Bestand pro Lager"

A supported question returns a plan. The CLI does not fetch business data.
The classifier supplies only a report ID. The catalogue and SQL policy
still control the SQL and row cap. There is no model download, external
inference service or new dependency. Free-form date, customer and location
filters are outside the five reports. Unsupported questions exit with code 2.
Word order is ignored and some paraphrases may be rejected or misclassified.
Show the selected report and grain to users before interpreting results.
German questions currently share the English report descriptions.

Run pytest tests/test_intent.py for bilingual and rejection examples.
The post-dbt integration harness requires identical English and German
plans for every catalogue entry before emitting the five SQL fixtures.

## Phase 6.6 — AI SQL Analyst

Run python scripts/configure.py before applying migration 0013. It appends
AI_PASSWORD if missing. Preserve this local secret across rebuilds and never
commit .env. The migration creates hub_ai_runtime with a SCRAM verifier.
Membership in hub_ai_reader requires explicit SET ROLE. The login has no
direct grants on Gold. Stop the analyst before downgrading to 0012.

Start the api and dashboard services with docker-compose.yml,
compose.powerbi.yaml and compose.streamlit.yaml. Open the dashboard on
localhost port 18501 and select AI SQL Analyst. Examples include
"What is total revenue?" and "Welche Region hat den höchsten Umsatz?".
Select auto, en or de for the response. Numbers come from approved aggregate
reports. All questions are independent and ignore dashboard date filters.
Clear conversation removes the up-to-ten turns held in session state.

The internal analyst service exposes no host port. Only the migration and
analyst receive its secret. The dashboard posts questions to /ask and never
receives SQL or credentials. The analyst validates the canonical query again,
uses a three-second timeout and checks the session user, active role and
read-only mode before fetching at most 100 rows. This is a local demo.
Keep it off public networks until authentication and access controls exist.

Foundation tests the runtime login using scripts/verify_analyst.sql and
exercises live English, German, inventory and unsupported chat requests
via dashboard/test_reporting.py after building Gold. Confirm these checks
before release. No external language model or conversational memory is used.

## Bilingual routing evaluation

Run `python -m pytest -q -s tests/test_ai_evaluation.py` in the rebuilt tests image.
The 40 regression questions cover five reports and unsupported requests equally in
English and German. They include familiar wording and two German cases used to
improve the classifier. Every regression decision must match its expected label.

The original planner declined all ten additional paraphrases. They are now
required regression cases using reviewed phrases in both languages. These
phrases are matched in order after removing conversational filler words.
Tests also check capitalization, polite prefixes and unsupported time and city
filters. All 50 primary prompts are known examples. Their pass rate measures
regression coverage, not accuracy on unseen language. Live dashboard tests
check returned values and database integration.

## Analyst audit events

The analyst writes one JSON event to stdout per question handled, including
validation failures. Filter Docker logs for analyst_request. Each event records
a random event ID, UTC timestamp, outcome, catalogue report name if selected,
returned row count and handler duration in milliseconds. Input validation
failures use zero duration. Invalid bodies receive HTTP 422 with invalid_input.

Events omit prompts, SQL, response values, exception text and user identity.
This is best-effort operational logging. Docker log rotation and container
removal can discard events. There is no durable audit archive or attribution
to individual users. Other application and server logs are separate.
