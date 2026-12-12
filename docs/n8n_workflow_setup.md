# n8n Workflow Setup – Help Desk Ticket Analysis

## Purpose
n8n connects the Help Desk dataset in NocoDB to the AI analysis workflow.

## Workflow files
- `workflows/1_main_help_desk_agent.json` – main chat agent.
- `workflows/2_query_help_desk_data.json` – reads and aggregates ticket records from NocoDB.
- `workflows/3_create_visual_chart.json` – prepares chart output.

## Setup
1. Sign in to your n8n instance.
2. Import each JSON file from the repository's `workflows/` folder.
3. Create an n8n credential for NocoDB using your own NocoDB API token.
4. In the query workflow, replace the NocoDB host and table ID placeholders with the values from your NocoDB project.
5. Add the required Anthropic credential for the Claude AI node.
6. Check that the model configured in the workflow is available to your Anthropic account and n8n version. Change it in n8n if necessary.
7. Save and test the query workflow first.
8. Test the chart workflow, then test the main chat agent.
9. Activate workflows only after all tests pass.

## Security
- Never commit API tokens, passwords, or private credentials to GitHub.
- Enter secrets directly into n8n Credentials.
- Do not share API tokens in chat or screenshots.

## Important
These workflow JSON files are templates. They are not connected to your NocoDB instance until credentials, host, and table ID are configured. A successful import does not by itself prove that the integration works.
