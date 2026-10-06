# Frontend Update — CSR Dashboard and Complaint List

## Navigation
The Streamlit sidebar contains exactly two navigation options:

1. Dashboard
2. List of complaints

Complaint creation is an action inside **List of complaints**, so it does not become a third navigation item.

## Dashboard
The dashboard displays:

- Total complaint tickets
- Open
- Resolved
- Escalated
- Waiting For Approval
- Interactive status distribution chart
- Interactive status bar chart
- Interactive complaint category/status stacked chart
- Category summary table

Plotly is used for the dashboard visuals. This keeps the dashboard self-contained in the Streamlit portfolio application rather than introducing a separate Power BI deployment.

## Complaint list
The list supports filtering by:

- Category
- Priority
- Status
- Search text

The complaint table can be selected row-by-row to open the full complaint details.

Complaint details include:

- Customer and complaint information
- AI category
- Priority and status
- Likely cause
- Findings
- Previous same-category complaints
- Evidence
- Recommended action
- Sample customer response
- Investigation trace
- Jira escalation confirmation when status is Waiting For Approval

## Seed data
The SQLite initialization now ensures at least **80 synthetic complaints** exist. The data covers:

- Billing
- Account
- Network connectivity
- Service activation
- Roaming
- Previous complaint / repeat complaint
- Other / clarification cases

The seeded records contain all four requested statuses:

- Open
- Resolved
- Escalated
- Waiting For Approval

Escalated records contain synthetic demo Jira ticket references, while Waiting For Approval records require CSR confirmation before a Jira ticket is created.

The seed logic is deterministic and only adds records when the database contains fewer than 80 complaints; it does not replace existing records.
