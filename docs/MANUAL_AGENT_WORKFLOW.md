# Manual Agent Workflow

The complaint agent is intentionally **not** executed when a complaint is created or when the application starts.

## CSR flow

1. CSR opens **List of complaints**.
2. Each complaint has **View** and **Run Agent** actions.
3. CSR clicks **Run Agent** for the ticket they want to test.
4. LangGraph runs the investigation. LangChain + LiteLLM Router performs classification. Billing complaints call Project 1 through the configured HTTP adapter.
5. The investigation result is saved to the complaint and an **AI investigation comment** is added to the ticket.
6. The ticket status is changed to **Waiting For Approval**. The agent does not resolve or escalate the complaint by itself.
7. The CSR reviews the investigation and clicks **Submit CSR decision** with exactly one outcome:
   - **Resolve and answer customer** → status `Resolved`; the customer response and CSR note are recorded.
   - **Move to In Progress** → status `In Progress`; the CSR note and customer response are recorded.
   - **Escalate to Jira** → the Jira request is created as part of the same submission, then the complaint status becomes `Escalated`.
8. If Jira creation fails, the complaint remains **Waiting For Approval** so the CSR can retry after fixing the Jira configuration.

## Ticket comments

The application maintains a comment timeline for every complaint. The AI investigation creates an `investigation` comment. The CSR decision creates a `csr_action` comment. Escalation creates an `escalation` comment containing the Jira result.

## Billing path

If the LLM classifies the complaint as `billing`, the LangGraph investigation node calls:

`PROJECT1_BILLING_API_URL + PROJECT1_BILLING_API_PATH`

The default path is `/billing/investigate` and the request body contains `customer_id` and `complaint`.

## Jira

`JIRA_DRY_RUN=true` means the application completes the local escalation workflow but does **not** create a real Jira ticket. The ticket detail page clearly labels the result as dry-run.

For a real Jira Service Management request, set:

```env
JIRA_DRY_RUN=false
JIRA_BASE_URL=https://your-site.atlassian.net
JIRA_EMAIL=your-email@example.com
JIRA_API_TOKEN=your-token
JIRA_PROJECT_KEY=TC
JIRA_REQUEST_TYPE_NAME=Complaint
```

The integration can discover the Service Management service desk from the project key and locate the request type by name. You can also provide `JIRA_SERVICE_DESK_ID` and `JIRA_REQUEST_TYPE_ID` explicitly.

If your request type has account-specific required custom fields, provide their IDs through the optional `JIRA_FIELD_*` variables in `.env`.

## Status model

`Open` → ticket has not been investigated or is awaiting normal CSR work.

`In Progress` → CSR chose to continue working the complaint after reviewing the investigation.

`Waiting For Approval` → AI investigation is complete and the CSR must submit the next action.

`Resolved` → CSR selected Resolve.

`Escalated` → CSR selected Escalate and Jira creation completed (or completed in dry-run mode).
