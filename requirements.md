# Project Requirement: AI Company Operating System

## 1. Goal

Build a Python-based AI Company Operating System where multiple AI employees work together like a real company.

The system will have:

* CEO AI
* HR AI
* CTO AI
* Project Manager AI
* Developer AI
* QA AI
* Tool Builder AI
* Other dynamically created employees

The company should manage tasks, communicate through internal mail, store files in a company drive, create new tools, assign tools to roles, and show live company activity through a web UI.

The backend should be built using Python Flask and connect to an already-hosted Ollama instance for LLM responses.

---

## 2. Core Concept

This is not a single chatbot.

It is an office simulation where each AI employee has:

* Name
* Role
* Department
* Manager
* Persona/system prompt
* Assigned tools
* Inbox
* Tasks
* Drive access
* Memory/context
* Reporting responsibility

Each agent should behave as if they are a real employee inside a company. They should not refer to other workers as AI agents. They should assume they are the only AI/system-aware entity, while other employees appear as normal colleagues.

---

## 3. Main Modules

### A. Agent / Employee System

Create a system to define and manage employees.

Each employee should have:

* id
* name
* role
* department
* manager_id
* system_prompt
* allowed_tools
* status: active, inactive, terminated
* created_at
* updated_at

Initial employees:

* CEO
* HR Manager
* CTO
* Project Manager
* Backend Developer
* Frontend Developer
* QA Engineer
* Tool Builder

The CEO should not directly execute technical work. The CEO should delegate, review, approve, reject, and escalate.

---

### B. Role System

Roles should be reusable templates.

Each role should define:

* role_name
* default_prompt
* responsibilities
* allowed_tools
* reporting_to
* success_criteria

HR should be able to create new roles and spawn new employees from those roles.

Example:

Backend Developer role:

* Writes backend code
* Uses Flask/Python tools
* Reports to CTO
* Can access Jira, Drive, Mail, Code Tool

---

### C. Task / Jira System

Build an internal task management system.

Each task should have:

* id
* title
* description
* project_id
* assigned_to
* created_by
* status
* priority
* parent_task_id
* dependencies
* acceptance_criteria
* result_summary
* created_at
* updated_at

Statuses:

* backlog
* assigned
* in_progress
* ready_for_review
* qa_pending
* qa_failed
* qa_passed
* done
* blocked
* escalated

Agents should pick tasks from their queue and process them.

---

### D. Internal Mail System

Build an internal mail system for agent communication.

Each mail should have:

* id
* from_employee_id
* to_employee_id
* subject
* body
* mail_type
* related_task_id
* related_project_id
* attachments
* read_status
* created_at

Required mail types:

* TASK_STARTED
* TASK_READY_FOR_QA
* QA_FAILED
* QA_PASSED
* BLOCKED
* ESCALATION
* TOOL_REQUEST
* TOOL_APPROVED
* GENERAL_UPDATE

Important rule:

Emails should trigger task updates automatically.

Example:

* TASK_READY_FOR_QA changes task status to qa_pending
* QA_FAILED changes task status to qa_failed and reassigns to developer
* QA_PASSED changes task status to done
* BLOCKED alerts manager
* ESCALATION alerts CEO

---

### E. Company Drive

Build a Drive system for files and outputs.

Each file should have:

* id
* project_id
* task_id
* uploaded_by_employee_id
* name
* path
* mime_type
* size
* source
* status
* version
* tags
* created_at
* updated_at

Statuses:

* draft
* ready_for_review
* approved
* rejected
* archived

Agents should not pass raw files in mail. They should pass file references.

Example:

File ID: F1001
Path: /projects/travel-chatbot/assets/hero-image.png
Status: approved

Required Drive features:

* upload file
* download file
* search file
* attach file to task
* share file with employee
* approve/reject file
* version file

---

### F. Tool Registry

Build a registry of tools available inside the company.

Each tool should have:

* id
* name
* description
* input_schema
* output_schema
* endpoint/function_name
* created_by
* status
* assigned_roles
* created_at

Tool statuses:

* requested
* in_development
* testing
* approved
* deprecated

Initial tools:

* MailTool
* TaskTool
* DriveTool
* WebSearchTool
* CodeTool
* ReportTool
* EmployeeTool

Agents should only access tools assigned to their role.

---

### G. Tool Creation Workflow

The company should be able to request and create tools.

Workflow:

1. Employee identifies blocker
2. Sends TOOL_REQUEST mail to manager
3. Manager reviews
4. CTO or CEO approves
5. Tool Builder receives task
6. Tool Builder creates tool
7. QA tests tool
8. Tool is added to Tool Registry
9. HR assigns tool to relevant roles

Example:

Developer says:
“I repeatedly need to validate JSON API responses.”

Tool request created:
“Create JsonValidationTool.”

Tool Builder creates it and registers it.

---

### H. Board / System Admin Layer

Create an invisible admin layer above the company.

This layer manages:

* agents
* prompts
* tools
* costs
* logs
* models
* system health

Agents should not know about this layer.

Admin UI can expose this layer to the human user.

---

## 4. Ollama Integration

Use the hosted Ollama instance as the LLM provider.

Create a flexible LLM client:

```python
class LLMClient:
    def chat(self, model, messages, temperature=0.7):
        pass
```

Requirements:

* Ollama URL should be configurable through .env
* Model name should be configurable per role
* Support different temperature per role
* Store every LLM request and response in logs
* Keep provider abstraction so Gemini/OpenAI can be added later

---

## 5. Agent Execution Loop

Each agent should follow this cycle:

1. Check inbox
2. Read assigned tasks
3. Understand current task
4. Use allowed tools
5. Produce output
6. Update task
7. Send mail to next person
8. Log action

Example developer flow:

1. Reads assigned task
2. Starts task
3. Sends TASK_STARTED mail
4. Writes code/output
5. Uploads result to Drive
6. Sends TASK_READY_FOR_QA mail
7. Task moves to qa_pending

Example QA flow:

1. Receives TASK_READY_FOR_QA
2. Tests output
3. If pass, sends QA_PASSED
4. If fail, sends QA_FAILED with issue details
5. Task is reassigned to developer if failed

---

## 6. Flask API

Create REST APIs for:

### Employees

* GET /api/employees
* POST /api/employees
* GET /api/employees/{id}
* PATCH /api/employees/{id}

### Roles

* GET /api/roles
* POST /api/roles
* PATCH /api/roles/{id}

### Tasks

* GET /api/tasks
* POST /api/tasks
* GET /api/tasks/{id}
* PATCH /api/tasks/{id}

### Mail

* GET /api/mail
* POST /api/mail
* GET /api/employees/{id}/inbox

### Drive

* GET /api/files
* POST /api/files/upload
* GET /api/files/{id}
* GET /api/files/{id}/download

### Tools

* GET /api/tools
* POST /api/tools
* PATCH /api/tools/{id}
* POST /api/tools/{id}/assign-role

### Company Runtime

* POST /api/company/start
* POST /api/company/stop
* POST /api/company/tick
* GET /api/company/status
* GET /api/company/activity

---

## 7. UI Requirement

Create a web UI to show what is happening inside the company.

Pages:

### Dashboard

Show:

* active employees
* active tasks
* blocked tasks
* completed tasks
* current agent activity
* recent mails
* recent drive uploads
* tool requests

### Company Org Chart

Show departments and reporting structure.

### Task Board

Kanban-style task board with statuses.

### Mail Viewer

Show internal mail between employees.

### Drive Viewer

Show uploaded project files and deliverables.

### Tool Registry

Show available tools and which roles can use them.

### Agent Activity Feed

Live log of:

* who is working
* what task they are doing
* what mail was sent
* what file was uploaded
* what tool was used

Use simple HTML/JS first. Fancy frontend is not required in V1.

---

## 8. Database

Use SQLite for V1.

Design tables:

* employees
* roles
* projects
* tasks
* mails
* files
* file_versions
* tools
* tool_role_permissions
* activity_logs
* llm_logs

Use SQLAlchemy ORM.

---

## 9. Project Structure

Suggested structure:

```text
ai_company_os/
│
├── app.py
├── config.py
├── requirements.txt
├── .env.example
│
├── models/
│   ├── employee.py
│   ├── role.py
│   ├── task.py
│   ├── mail.py
│   ├── drive_file.py
│   ├── tool.py
│   └── log.py
│
├── services/
│   ├── llm_client.py
│   ├── agent_runner.py
│   ├── mail_service.py
│   ├── task_service.py
│   ├── drive_service.py
│   ├── tool_service.py
│   └── company_runtime.py
│
├── tools/
│   ├── base_tool.py
│   ├── mail_tool.py
│   ├── task_tool.py
│   ├── drive_tool.py
│   └── report_tool.py
│
├── agents/
│   ├── base_agent.py
│   ├── ceo_agent.py
│   ├── hr_agent.py
│   ├── cto_agent.py
│   ├── developer_agent.py
│   └── qa_agent.py
│
├── templates/
│   ├── dashboard.html
│   ├── tasks.html
│   ├── mail.html
│   ├── drive.html
│   └── tools.html
│
└── static/
    ├── app.js
    └── style.css
```

---

## 10. V1 Demo Flow

Implement one full demo flow:

User creates project:

“Build a simple travel chatbot landing page.”

System flow:

1. CEO receives project
2. CEO creates project plan
3. CEO delegates to CTO
4. CTO creates developer task
5. Developer completes task
6. Developer uploads output to Drive
7. Developer sends TASK_READY_FOR_QA
8. QA tests
9. QA passes or fails
10. CEO receives final report
11. Dashboard shows entire activity

---

## 11. Success Criteria

The system is successful when:

* A human user can submit a project
* CEO can break it into tasks
* Employees can communicate through mail
* Tasks move through statuses automatically
* Files can be stored and shared through Drive
* QA can pass/fail work
* Tool requests can be created
* UI shows live company activity
* Ollama is used for agent reasoning
* Agents behave like employees, not like AI bots

---

## 12. Important Behavior Rules

Agents must not say:

* “As an AI language model”
* “Since we are both AI”
* “I am an AI agent”
* “I cannot because I am not human”

Agents should speak like employees.

Example:

Good:

“I have completed the backend API and uploaded the implementation notes to Drive.”

Bad:

“As an AI agent, I have generated the backend API.”

---

## 13. Build Priority

Build in this order:

1. Database models
2. Basic Flask API
3. Employees and roles
4. Tasks
5. Mail system
6. Drive system
7. Tool registry
8. Ollama LLM client
9. Agent execution loop
10. Dashboard UI
11. Demo project workflow
12. Tool creation workflow

---

## 14. Notes

Keep the implementation simple but modular.

Avoid overengineering V1.

The first goal is not perfect intelligence.
The first goal is a working office where agents can:

* receive work
* communicate
* store files
* hand off tasks
* report progress
* escalate problems
* complete a project




---
# The later addition - Tool Developer Role

100%. **Tool Developer should be a core founding role**, not something added later.

Actually, your first company structure should be:

```text
CEO
HR
CTO
Project Manager
Tool Developer
Developer
QA
```

Tool Developer’s job:

```text
Build internal tools
Improve existing tools
Create tool schemas
Connect APIs
Write tool documentation
Maintain tool permissions
Fix broken tools
```

Important distinction:

```text
Developer = builds client/project output
Tool Developer = builds company capability
```

Example:

A normal developer builds the travel chatbot.

The Tool Developer builds:

```text
ImageSearchTool
ScreenshotTool
CodeRunnerTool
WebsiteDeployTool
PDFReaderTool
QAReportTool
```

So the company becomes stronger after every project.

I would update the requirement like this:

```text
Tool Developer must be included as an initial employee and initial role.

The Tool Developer reports to the CTO.

The Tool Developer owns the Tool Registry and Tool Creation Workflow.

No new internal tool can become available to employees until:
1. Tool Developer builds/registers it
2. QA validates it
3. CTO approves it
4. HR assigns it to roles
```

And add these task types:

```text
CLIENT_TASK
INTERNAL_TOOL_TASK
BUG_FIX_TASK
TOOL_IMPROVEMENT_TASK
RESEARCH_TASK
QA_TASK
```

This is a strong move. Without Tool Developer, your “AI company” stays dependent on whatever tools you manually give it. With Tool Developer, the company can grow its own hands.
