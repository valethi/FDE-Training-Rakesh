# Fetching requirements from JIRA and Confluence via the Atlassian MCP

Read this only when the input comes from JIRA or Confluence.

## 1. Find the tools

Tool names depend on which Atlassian MCP server is connected. Search the available tools (e.g. with ToolSearch for "atlassian", "jira", "confluence") and use whichever set is present.

| Purpose | Official Atlassian remote MCP (e.g. `mcp__claude_ai_Atlassian__*`, `mcp__atlassian__*`) | Community `mcp-atlassian` server |
|---|---|---|
| List sites / cloud ID | `getAccessibleAtlassianResources` | not needed (URL is configured) |
| Get one issue | `getJiraIssue` (cloudId, issueIdOrKey) | `jira_get_issue` |
| Search issues | `searchJiraIssuesUsingJql` | `jira_search` |
| Issue links | `getJiraIssueRemoteIssueLinks` | included in `jira_get_issue` |
| Get a page | `getConfluencePage` (cloudId, pageId) | `confluence_get_page` |
| Search pages | `searchConfluenceUsingCql` | `confluence_search` |
| Child pages | `getConfluencePageDescendants` | `confluence_get_page_children` |
| Page comments | `getConfluencePageFooterComments` | `confluence_get_comments` |
| Generic search | `search` (Rovo search, if offered) | – |

If only `authenticate` / `complete_authentication` tools are visible, the server is not signed in: tell the user, and offer to start authentication or to continue from pasted text.

If no Atlassian tools exist at all, say so plainly. Never invent issue or page contents.

## 2. Resolve the input

- **Issue key** (`ABC-123`): fetch it directly.
- **Epic**: fetch the epic, then its children with JQL `parent = ABC-100 ORDER BY rank` (company-managed projects may need `"Epic Link" = ABC-100`).
- **JQL given by the user**: run it as-is; cap at 50 issues and tell the user if results were truncated.
- **Confluence URL**: the page ID is the number after `/pages/` in the URL. A `/wiki/x/<tinyid>` short link must be resolved via search or by asking the user.
- **Page title / space**: CQL `title = "Checkout Redesign" AND space = "PROD"`, or `text ~ "checkout redesign" AND type = page`.
- **Cloud ID**: call the resources tool once and reuse the ID. If there are several sites, pick the one matching the URL the user gave, otherwise ask.

## 3. Follow context one level deep

From a JIRA issue: sub-tasks, linked issues ("relates to", "blocks", "is blocked by"), the parent epic, and Confluence pages linked in remote links. From a Confluence page: direct child pages and footer comments. Stop at one level unless the user asks for more, since deep crawls pull in unrelated material and slow things down.

## 4. Field mapping

| Source field | Use in the requirements doc |
|---|---|
| Summary / page title | Document title, feature-area headings |
| Description / page body | Background, scope, functional requirements |
| Acceptance criteria field or "AC" section in description | Acceptance criteria (keep wording, normalise to Given/When/Then) |
| Story issues | User stories (US-xxx), cite key |
| Priority | MoSCoW: Highest/High → Must, Medium → Should, Low/Lowest → Could |
| Labels / components | Feature grouping, scope |
| Fix version / due date | Constraints (timeline) |
| Comments | Decisions and clarifications only; unresolved debate → Open Questions |
| Status (Done, In Progress) | Mention in Sources table; flag if requirements are written for already-done work |
| Attachments | List names in Sources; read text attachments only if a tool exposes them |

Confluence bodies may come back as storage-format HTML or ADF JSON. Extract the text, tables and lists; ignore macros' markup.

## 5. Citing sources

In the document's Sources row and in every Source column, cite `ABC-123` or the Confluence page title, and put full URLs in the Sources row of the header table (`https://<site>.atlassian.net/browse/ABC-123`, `https://<site>.atlassian.net/wiki/spaces/<SPACE>/pages/<id>`).

## 6. Writing back (only on explicit request)

Creating a Confluence page (`createConfluencePage` / `confluence_create_page`) or JIRA issues (`createJiraIssue` / `jira_create_issue`) changes shared systems. Do it only when the user asks, confirm the space/project and parent first, and convert the Markdown to the format the tool expects.
