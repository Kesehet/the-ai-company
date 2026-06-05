# Add-On Requirement: HR, Requirements Intake, Real Employees, and Quality Gates

## Goal

Improve the AI Company OS so the company does not blindly execute vague tasks. The system must first collect proper requirements, hire/assign suitable employees, create realistic teams, enforce quality standards, and prevent weak outputs from being approved too easily.

---

## 1. New Core Roles

Add these mandatory founding roles:

### CEO

Owns client happiness, final approval, quality bar, business outcome, and escalation.

### Client Success Manager / Business Analyst

Takes requirements from the customer before work begins.

Responsibilities:

* Ask clarifying questions
* Identify missing requirements
* Convert vague requests into a proper project brief
* Confirm scope with the customer
* Create acceptance criteria
* Hand over approved brief to CEO/PM

### HR Manager

Creates realistic employees and role assignments.

Responsibilities:

* Maintain role templates
* Hire employees from role templates
* Generate employee names
* Assign departments
* Assign managers
* Assign tools
* Track employee workload
* Prevent unqualified employees from receiving tasks

### Project Manager

Breaks approved requirements into tasks and tracks delivery.

### CTO

Owns technical architecture and technical quality.

### Tool Developer

Builds and maintains internal tools.

### Developer

Builds project deliverables.

### Designer / UI Specialist

Required for any visual/web/UI task.

### QA Engineer

Tests against acceptance criteria, not just “does file exist.”

---

## 2. Requirement Intake Flow

Before CEO starts execution, system must check whether the customer request is clear enough.

If request is vague, CEO or Business Analyst must return questions.

Example:

Customer:
“Make me a webpage.”

System must not immediately build.

Business Analyst should ask:

* What is the business/product?
* Who is the target audience?
* What is the goal of the page?
* What sections are required?
* Should it be modern, corporate, playful, luxury, etc.?
* Do we need copywriting?
* Do we need images/assets?
* Should it be responsive?
* Is this only HTML or HTML/CSS/JS?
* What is the success criteria?

Only after enough information is collected should the project move to execution.

---

## 3. Requirement Completeness Score

Add a requirement scoring system.

Each project gets a score from 0 to 100.

Score categories:

* Business goal clarity: 20
* Target audience clarity: 15
* Deliverables clarity: 20
* Design/style clarity: 15
* Technical constraints: 15
* Acceptance criteria: 15

Rules:

* Below 60: must ask customer questions
* 60–80: can proceed with assumptions, but assumptions must be documented
* Above 80: ready for execution

---

## 4. Project Brief Object

Create a structured project brief before tasks are created.

Fields:

```json
{
  "project_id": "P001",
  "client_request": "",
  "business_goal": "",
  "target_audience": "",
  "deliverables": [],
  "style_direction": "",
  "technical_requirements": [],
  "content_requirements": [],
  "asset_requirements": [],
  "acceptance_criteria": [],
  "assumptions": [],
  "open_questions": [],
  "requirement_score": 0,
  "approved_by_customer": false
}
```

No task should be created until this object exists.

---

## 5. HR Hiring System

HR must create employees as real people, not generic bots.

Each employee should have:

```json
{
  "id": "EMP001",
  "name": "Aisha Verma",
  "role": "Frontend Developer",
  "department": "Engineering",
  "manager_id": "EMP003",
  "experience_level": "Mid-level",
  "specialties": ["HTML", "CSS", "Responsive UI"],
  "personality": "clear, practical, detail-oriented",
  "work_style": "asks questions before building",
  "avatar_color": "#7C3AED",
  "status": "available"
}
```

Names should be randomly generated from a name pool.

The UI should show:

* Employee name
* Role
* Department
* Manager
* Current task
* Status
* Recent activity

Do not show them as “Agent 1” or “Developer Bot.”

---

## 6. Role Assignment Rules

The company must assign work based on role suitability.

Example for webpage project:

Required team:

* Business Analyst
* UI Designer
* Frontend Developer
* QA Engineer
* Project Manager
* CEO reviewer

A developer alone should not complete and approve a webpage.

Rules:

* Webpage task requires UI Designer before Developer
* Developer cannot approve own work
* QA must test against acceptance criteria
* CEO must review final output for customer-facing deliverables

---

## 7. Quality Gates

Add quality gates between stages.

For webpage projects:

### Gate 1: Requirement Approval

Business Analyst confirms requirements.

### Gate 2: Design Approval

Designer creates layout/content direction.

### Gate 3: Development Completion

Developer builds deliverable.

### Gate 4: QA Review

QA checks against acceptance criteria.

### Gate 5: CEO Final Review

CEO checks if client would actually be happy.

Only then mark done.

---

## 8. QA Must Be Strict

QA must not approve simple/generic output.

QA should check:

* Does it match the project brief?
* Is it visually acceptable?
* Is it responsive?
* Is the copy specific or generic?
* Are required sections present?
* Are buttons/forms meaningful?
* Are assets included or properly referenced?
* Are there obvious placeholder sections?
* Is the footer year correct?
* Is the final output usable?

If weak, QA must send QA_FAILED mail with exact issues.

Example failure:

```json
{
  "mail_type": "QA_FAILED",
  "task_id": "T102",
  "issues": [
    "Page copy is generic and not specific to client requirement.",
    "No CSS implementation found.",
    "No responsive design verification.",
    "No clear chatbot UI section.",
    "Footer year is outdated."
  ],
  "required_fix": "Developer must revise with specific copy, styling, responsive layout, and chatbot CTA section."
}
```

---

## 9. CEO Review Rules

CEO must ask:

* Would the client be happy with this?
* Does this look professional?
* Is this better than a basic template?
* Did the team follow requirements?
* Is there enough polish?
* Should this go back to design/development?

CEO can reject QA-approved work.

---

## 10. Customer Question Flow

Add API endpoint:

POST /api/projects/intake

Input:

```json
{
  "request": "Make me a webpage"
}
```

Output if incomplete:

```json
{
  "status": "needs_clarification",
  "questions": [
    "What is the purpose of the webpage?",
    "Who is the target audience?",
    "Do you need only HTML or complete HTML/CSS/JS?"
  ],
  "requirement_score": 35
}
```

Output if ready:

```json
{
  "status": "ready",
  "project_brief": {}
}
```

---

## 11. UI Updates

Add these dashboard sections:

### People View

Show employees as real people with cards.

### Org Chart

Show who reports to whom.

### Current Work

Show:

* who is working
* what they are doing
* current stage
* blockers

### Project Brief View

Show:

* requirement score
* open questions
* assumptions
* approved criteria

### Quality Gate View

Show each stage:

* Requirements
* Design
* Development
* QA
* CEO Review
* Done

---

## 12. Important Rule

No task should be marked done just because an employee created a file.

Done means:

* requirement understood
* correct team assigned
* output created
* QA passed
* CEO accepted
* final deliverable stored in Drive

---

## 13. Demo Test Case

Input:
“Make a webpage for a travel chatbot.”

Expected behavior:
The system should not directly generate HTML.

It should ask:

* Is this for a travel agency, tourism board, or SaaS product?
* What is the target user?
* What sections do you want?
* Do you want a chatbot demo area?
* Should it be modern/luxury/friendly?
* Should I create HTML only or HTML/CSS/JS?

Only after answers should it proceed.
