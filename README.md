# AI Company OS

A Python/Flask office simulator where a customer talks to the CEO, the company clarifies requirements, HR staffs the right team, employees work through internal mail/tasks/Drive/tools, QA enforces gates, and the CEO returns the final deliverable to the customer.

Open the app:

```powershell
.\.venv\Scripts\python.exe -m flask --app app run --host 127.0.0.1 --port 5000
```

Then visit:

- Customer chat: http://127.0.0.1:5000/chat
- Dashboard: http://127.0.0.1:5000/dashboard
- Tools: http://127.0.0.1:5000/tools
- Drive: http://127.0.0.1:5000/drive

## What It Does

The system behaves like a small company, not a single chatbot.

1. Customer sends a request to the CEO.
2. The company checks if requirements are complete enough.
3. HR staffs the project with suitable people.
4. If a needed internal tool is missing, Tool Developer builds it.
5. QA validates tools and final work.
6. CTO approves internal tools.
7. HR assigns tools to roles.
8. Project team creates the deliverable.
9. Project Manager reports to CEO.
10. CEO returns the final file/package in chat.

## Main Screens

| Page | Purpose |
|---|---|
| `/chat` | Customer talks to CEO, starts new projects, receives final file links |
| `/dashboard` | Company overview, active work, quality gates, staffing decisions |
| `/org` | Employees, roles, managers, current task status |
| `/tasks` | Internal task board |
| `/mail` | Internal employee communication |
| `/drive` | Internal files and deliverables |
| `/tools` | Tool registry, descriptions, input/output parameters, assigned roles |
| `/activity` | Runtime event log |

## Interactive Quick Start

### 1. Ask For Work

Use `/chat` and send a complete request, for example:

```text
Purpose: create a concise markdown report for an internal reader.
I need a .md file.
It should include Summary, Current Data, Comparison, Observations, and Conclusion.
Technical requirement: use latest external web data if needed and cite the source.
Success criteria: clean markdown, requested sections, useful text, and no HTML.
```

If the request is vague, the CEO asks clarification questions instead of starting work.

### 2. Watch Staffing

Go to `/dashboard`.

The `Project staffing` panel shows who HR staffed and who was released from the project because they were not a fit.

### 3. Watch Tools

If the brief needs external/current data, the company creates a tool workflow:

```text
Tool Developer -> QA -> CTO -> HR -> Assigned Role
```

Then `/tools` shows the tool, schemas, status, and assigned roles.

### 4. Receive Final File

When the CEO approves the result, chat includes:

```text
Final file: /api/projects/{id}/deliverable/download
Project package: /api/projects/{id}/deliverables.zip
```

The zip contains customer-facing output only, not internal planning files.

## Current Roles

Founding roles include:

- CEO
- Client Success Manager / Business Analyst
- HR Manager
- CTO
- Project Manager
- Tool Developer
- Designer / UI Specialist
- Frontend Developer
- Developer
- QA Engineer

HR can also create new roles automatically when a project needs specialists, such as:

- Research Analyst
- Report Writer
- Data Researcher
- Project Coordinator

## Quality Gates

Projects move through:

```text
Requirements -> Design -> Development -> QA -> CEO Review -> Done
```

For non-visual deliverables, Design can be skipped.

Done means:

- requirements were understood
- proper team was staffed
- required tools were available
- final output was created
- QA passed it against acceptance criteria
- Project Manager reported to CEO
- CEO approved it
- customer received the final file/package

## API Examples

### Requirement Intake

```powershell
Invoke-RestMethod http://127.0.0.1:5000/api/projects/intake `
  -Method POST `
  -ContentType "application/json" `
  -Body '{"request":"Make me a webpage"}'
```

Expected result: `needs_clarification`.

### Send CEO Chat Message

```powershell
Invoke-RestMethod http://127.0.0.1:5000/api/chat `
  -Method POST `
  -ContentType "application/json" `
  -Body '{"message":"Purpose: create a concise markdown report. I need a .md file. It should include Summary and Conclusion. Success criteria: clean markdown and useful text."}'
```

### View Tools

```powershell
Invoke-RestMethod http://127.0.0.1:5000/api/tools
```

### View Project Staffing

```powershell
Invoke-RestMethod "http://127.0.0.1:5000/api/staffing?project_id=1"
```

### Download Final Deliverable

```powershell
Invoke-WebRequest http://127.0.0.1:5000/api/projects/1/deliverable/download -OutFile final-output
```

### Download Customer Package

```powershell
Invoke-WebRequest http://127.0.0.1:5000/api/projects/1/deliverables.zip -OutFile project-package.zip
```

## Environment

Copy `.env.example` to `.env` if you want custom settings:

```text
DATABASE_URL=sqlite:///company.db
OLLAMA_URL=http://127.0.0.1:11434
OLLAMA_MODEL=llama3.2:3b
RUNTIME_TICK_SECONDS=2
LLM_TIMEOUT_SECONDS=20
SECRET_KEY=dev
```

Ollama should be running before project execution:

```powershell
ollama serve
```

## Project Structure

```text
app.py              Flask app, models, APIs, runtime, workflows
templates/          HTML shell
static/app.js       Frontend behavior
static/style.css    UI styling
company_drive/      Generated internal and final files
instance/           SQLite database
requirements.txt    Python dependencies
```

## Notes

This is a compact V1. The goal is to prove the operating model:

- intake before execution
- adaptive staffing
- internal tools
- quality gates
- customer-facing final delivery

The implementation is intentionally small so behavior can evolve quickly.
