import json
import os
import re
import threading
import time
import zipfile
from datetime import datetime
from pathlib import Path
from io import BytesIO

import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, send_file
from flask_sqlalchemy import SQLAlchemy

load_dotenv()
db = SQLAlchemy()
BASE = Path(__file__).parent
DRIVE = BASE / "company_drive"
TASK_STATUSES = ["backlog", "assigned", "in_progress", "ready_for_review", "qa_pending", "qa_failed", "qa_passed", "done", "blocked", "escalated"]
GATE_STAGES = ["Requirements", "Design", "Development", "QA", "CEO Review", "Done"]
NAME_POOL = ["Aisha Verma", "Marcus Reed", "Priya Nair", "Omar Haddad", "Elena Cruz", "Nolan Price", "Maya Shah", "Theo Bennett", "Sara Kim", "Jon Bell"]
AVATAR_COLORS = ["#0F766E", "#7C3AED", "#2563EB", "#B45309", "#BE123C", "#047857", "#4338CA", "#C2410C"]
RUNTIME_LOCK = threading.Lock()
WORKER_THREAD = None


def now():
    return datetime.utcnow().isoformat(timespec="seconds")


def dumps(v):
    return json.dumps(v or [])


def loads(v):
    try:
        return json.loads(v or "[]")
    except json.JSONDecodeError:
        return []


class JsonModel:
    id = db.Column(db.Integer, primary_key=True)

    def dict(self):
        out = {}
        for c in self.__table__.columns:
            v = getattr(self, c.name)
            out[c.name] = loads(v) if c.name in {"allowed_tools", "responsibilities", "success_criteria", "dependencies", "acceptance_criteria", "attachments", "tags", "input_schema", "output_schema", "assigned_roles", "specialties", "deliverables", "technical_requirements", "content_requirements", "asset_requirements", "assumptions", "open_questions", "issues"} else v
        return out


class Role(db.Model, JsonModel):
    role_name = db.Column(db.String, unique=True, nullable=False)
    default_prompt = db.Column(db.Text, default="")
    responsibilities = db.Column(db.Text, default="[]")
    allowed_tools = db.Column(db.Text, default="[]")
    reporting_to = db.Column(db.String, default="")
    success_criteria = db.Column(db.Text, default="[]")
    model = db.Column(db.String, default=lambda: os.getenv("OLLAMA_MODEL", "llama3.2:3b"))
    temperature = db.Column(db.Float, default=0.7)


class Employee(db.Model, JsonModel):
    name = db.Column(db.String, nullable=False)
    role = db.Column(db.String, nullable=False)
    department = db.Column(db.String, default="")
    manager_id = db.Column(db.Integer)
    system_prompt = db.Column(db.Text, default="")
    allowed_tools = db.Column(db.Text, default="[]")
    status = db.Column(db.String, default="active")
    experience_level = db.Column(db.String, default="Mid-level")
    specialties = db.Column(db.Text, default="[]")
    personality = db.Column(db.String, default="clear, practical, detail-oriented")
    work_style = db.Column(db.String, default="asks questions before building")
    avatar_color = db.Column(db.String, default="#0F766E")
    current_task_id = db.Column(db.Integer)
    created_at = db.Column(db.String, default=now)
    updated_at = db.Column(db.String, default=now)


class Project(db.Model, JsonModel):
    title = db.Column(db.String, nullable=False)
    description = db.Column(db.Text, default="")
    status = db.Column(db.String, default="active")
    created_by = db.Column(db.String, default="human")
    created_at = db.Column(db.String, default=now)
    updated_at = db.Column(db.String, default=now)


class ProjectBrief(db.Model, JsonModel):
    project_id = db.Column(db.Integer, nullable=False, unique=True)
    client_request = db.Column(db.Text, default="")
    business_goal = db.Column(db.Text, default="")
    target_audience = db.Column(db.Text, default="")
    deliverables = db.Column(db.Text, default="[]")
    style_direction = db.Column(db.Text, default="")
    technical_requirements = db.Column(db.Text, default="[]")
    content_requirements = db.Column(db.Text, default="[]")
    asset_requirements = db.Column(db.Text, default="[]")
    acceptance_criteria = db.Column(db.Text, default="[]")
    assumptions = db.Column(db.Text, default="[]")
    open_questions = db.Column(db.Text, default="[]")
    requirement_score = db.Column(db.Integer, default=0)
    approved_by_customer = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.String, default=now)
    updated_at = db.Column(db.String, default=now)


class QualityGate(db.Model, JsonModel):
    project_id = db.Column(db.Integer, nullable=False)
    stage = db.Column(db.String, nullable=False)
    status = db.Column(db.String, default="pending")
    owner_id = db.Column(db.Integer)
    notes = db.Column(db.Text, default="")
    issues = db.Column(db.Text, default="[]")
    updated_at = db.Column(db.String, default=now)


class CustomerMessage(db.Model, JsonModel):
    speaker = db.Column(db.String, nullable=False)
    body = db.Column(db.Text, default="")
    project_id = db.Column(db.Integer)
    conversation_id = db.Column(db.String, default="")
    created_at = db.Column(db.String, default=now)


class ProjectStaffing(db.Model, JsonModel):
    project_id = db.Column(db.Integer, nullable=False)
    employee_id = db.Column(db.Integer)
    role_name = db.Column(db.String, nullable=False)
    action = db.Column(db.String, nullable=False)
    reason = db.Column(db.Text, default="")
    created_at = db.Column(db.String, default=now)


class Task(db.Model, JsonModel):
    title = db.Column(db.String, nullable=False)
    description = db.Column(db.Text, default="")
    project_id = db.Column(db.Integer)
    assigned_to = db.Column(db.Integer)
    created_by = db.Column(db.Integer)
    status = db.Column(db.String, default="backlog")
    priority = db.Column(db.String, default="normal")
    task_type = db.Column(db.String, default="CLIENT_TASK")
    parent_task_id = db.Column(db.Integer)
    dependencies = db.Column(db.Text, default="[]")
    acceptance_criteria = db.Column(db.Text, default="[]")
    result_summary = db.Column(db.Text, default="")
    created_at = db.Column(db.String, default=now)
    updated_at = db.Column(db.String, default=now)


class Mail(db.Model, JsonModel):
    from_employee_id = db.Column(db.Integer)
    to_employee_id = db.Column(db.Integer)
    subject = db.Column(db.String, nullable=False)
    body = db.Column(db.Text, default="")
    mail_type = db.Column(db.String, default="GENERAL_UPDATE")
    related_task_id = db.Column(db.Integer)
    related_project_id = db.Column(db.Integer)
    attachments = db.Column(db.Text, default="[]")
    read_status = db.Column(db.String, default="unread")
    created_at = db.Column(db.String, default=now)


class DriveFile(db.Model, JsonModel):
    project_id = db.Column(db.Integer)
    task_id = db.Column(db.Integer)
    uploaded_by_employee_id = db.Column(db.Integer)
    name = db.Column(db.String, nullable=False)
    path = db.Column(db.String, nullable=False)
    mime_type = db.Column(db.String, default="text/plain")
    size = db.Column(db.Integer, default=0)
    source = db.Column(db.String, default="generated")
    status = db.Column(db.String, default="draft")
    version = db.Column(db.Integer, default=1)
    tags = db.Column(db.Text, default="[]")
    created_at = db.Column(db.String, default=now)
    updated_at = db.Column(db.String, default=now)


class FileVersion(db.Model, JsonModel):
    file_id = db.Column(db.Integer, nullable=False)
    version = db.Column(db.Integer, nullable=False)
    path = db.Column(db.String, nullable=False)
    created_at = db.Column(db.String, default=now)


class Tool(db.Model, JsonModel):
    name = db.Column(db.String, unique=True, nullable=False)
    description = db.Column(db.Text, default="")
    input_schema = db.Column(db.Text, default="{}")
    output_schema = db.Column(db.Text, default="{}")
    function_name = db.Column(db.String, default="")
    created_by = db.Column(db.Integer)
    status = db.Column(db.String, default="approved")
    assigned_roles = db.Column(db.Text, default="[]")
    created_at = db.Column(db.String, default=now)


class ToolRolePermission(db.Model, JsonModel):
    tool_id = db.Column(db.Integer, nullable=False)
    role_name = db.Column(db.String, nullable=False)


class ActivityLog(db.Model, JsonModel):
    actor_id = db.Column(db.Integer)
    action = db.Column(db.String, nullable=False)
    detail = db.Column(db.Text, default="")
    created_at = db.Column(db.String, default=now)


class LLMLog(db.Model, JsonModel):
    provider = db.Column(db.String, default="ollama")
    model = db.Column(db.String, default="")
    messages = db.Column(db.Text, default="[]")
    response = db.Column(db.Text, default="")
    created_at = db.Column(db.String, default=now)


class LLMClient:
    def chat(self, model, messages, temperature=0.7):
        url = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
        text = ""
        try:
            r = requests.post(f"{url}/api/chat", json={"model": model, "messages": messages, "stream": False, "options": {"temperature": temperature}}, timeout=float(os.getenv("LLM_TIMEOUT_SECONDS", "90")))
            r.raise_for_status()
            text = r.json().get("message", {}).get("content", "")
        except Exception as e:
            text = f"Ollama unavailable: {e}"
        db.session.add(LLMLog(model=model, messages=json.dumps(messages), response=text))
        db.session.commit()
        return text


def app_factory():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev")
    app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DATABASE_URL", "sqlite:///company.db")
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    db.init_app(app)
    with app.app_context():
        DRIVE.mkdir(exist_ok=True)
        db.create_all()
        ensure_schema()
        seed()
    routes(app)
    return app


def ensure_schema():
    additions = {
        "employee": {
            "experience_level": "VARCHAR DEFAULT 'Mid-level'",
            "specialties": "TEXT DEFAULT '[]'",
            "personality": "VARCHAR DEFAULT 'clear, practical, detail-oriented'",
            "work_style": "VARCHAR DEFAULT 'asks questions before building'",
            "avatar_color": "VARCHAR DEFAULT '#0F766E'",
            "current_task_id": "INTEGER",
        },
        "customer_message": {
            "conversation_id": "VARCHAR DEFAULT ''",
        }
    }
    with db.engine.begin() as conn:
        for table, columns in additions.items():
            existing = {row[1] for row in conn.exec_driver_sql(f"PRAGMA table_info({table})")}
            for name, ddl in columns.items():
                if name not in existing:
                    conn.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")


def log(action, detail="", actor_id=None):
    db.session.add(ActivityLog(actor_id=actor_id, action=action, detail=detail))
    db.session.commit()


def employees_by_role(role):
    return Employee.query.filter(Employee.role == role, Employee.status != "terminated").first()


def send_mail(from_id, to_id, subject, body, mail_type="GENERAL_UPDATE", task_id=None, project_id=None, attachments=None):
    m = Mail(from_employee_id=from_id, to_employee_id=to_id, subject=subject, body=body, mail_type=mail_type, related_task_id=task_id, related_project_id=project_id, attachments=dumps(attachments))
    db.session.add(m)
    apply_mail_effects(m)
    db.session.commit()
    log("mail_sent", f"{mail_type}: {subject}", from_id)
    return m


def apply_mail_effects(m):
    task = Task.query.get(m.related_task_id) if m.related_task_id else None
    if not task:
        return
    dev = employees_by_role("Developer") or employees_by_role("Backend Developer")
    ceo = employees_by_role("CEO")
    effects = {"TASK_READY_FOR_QA": "qa_pending", "QA_FAILED": "qa_failed", "CEO_APPROVED": "done", "BLOCKED": "blocked", "ESCALATION": "escalated"}
    if m.mail_type in effects:
        task.status = effects[m.mail_type]
        task.updated_at = now()
    if m.mail_type == "QA_FAILED" and dev:
        task.assigned_to = dev.id
    if m.mail_type == "ESCALATION" and ceo:
        m.to_employee_id = ceo.id


def upload_text(project_id, task_id, employee_id, name, text, status="draft", tags=None):
    folder = DRIVE / f"project_{project_id or 'general'}"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text(text, encoding="utf-8")
    f = DriveFile(project_id=project_id, task_id=task_id, uploaded_by_employee_id=employee_id, name=name, path=str(path), size=path.stat().st_size, status=status, tags=dumps(tags))
    db.session.add(f)
    db.session.flush()
    db.session.add(FileVersion(file_id=f.id, version=1, path=str(path)))
    db.session.commit()
    log("file_uploaded", name, employee_id)
    return f


def brief_text(text_or_brief):
    if isinstance(text_or_brief, ProjectBrief):
        return " ".join([
            text_or_brief.client_request or "",
            " ".join(loads(text_or_brief.deliverables)),
            " ".join(loads(text_or_brief.technical_requirements)),
        ])
    return text_or_brief or ""


def deliverable_kind(text_or_brief):
    text = brief_text(text_or_brief).lower()
    if any(w in text for w in [".md", "markdown", "report", "document", "write-up", "writeup"]):
        return "markdown"
    if any(w in text for w in [".html", "webpage", "landing", "website", "html", "css", "responsive ui"]):
        return "webpage"
    return "markdown"


def requested_filename(text_or_brief):
    text = brief_text(text_or_brief)
    match = re.search(r"[\w-]+\.(?:md|html|txt|json|csv|pdf|docx)", text, re.I)
    return match.group(0).lower() if match else None


def slug(text):
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    stop = {"i", "a", "an", "it", "the", "and", "or", "for", "with", "this", "that", "will", "need", "needs", "create", "make", "report", "markdown", "md", "html", "css", "js", "file", "output", "include", "includes", "should", "have"}
    useful = [w for w in words if w not in stop]
    return "-".join(useful[:4]) or "deliverable"


def requested_extension(text_or_brief):
    name = requested_filename(text_or_brief)
    if name:
        return Path(name).suffix.lower()
    text = brief_text(text_or_brief).lower()
    if ".md" in text or "markdown" in text:
        return ".md"
    if ".html" in text or "html" in text or "webpage" in text or "website" in text:
        return ".html"
    if ".txt" in text:
        return ".txt"
    if ".json" in text:
        return ".json"
    if ".csv" in text:
        return ".csv"
    return ".md"


def deliverable_filename(brief):
    return requested_filename(brief) or f"{slug(brief.client_request if brief else '')}{requested_extension(brief)}"


def latest_deliverable(project_id):
    brief = project_brief(project_id)
    if not brief:
        return "", None
    return latest_drive_text(project_id, deliverable_filename(brief))


def infer_project_title(text):
    return " ".join(re.findall(r"[A-Za-z0-9]+", (text or ""))[:6]) or "Customer project"


def run_tick():
    task = Task.query.filter(Task.status.in_(["assigned", "qa_pending", "qa_failed"])).order_by(Task.updated_at).first()
    if not task:
        log("tick_idle", "No runnable tasks")
        return {"message": "No runnable tasks"}
    emp = Employee.query.get(task.assigned_to)
    if not emp:
        task.status = "blocked"
        db.session.commit()
        return {"message": "Task blocked: no assignee"}
    if task.status in {"assigned", "qa_failed"} and emp.role == "Tool Developer" and task.task_type in {"INTERNAL_TOOL_TASK", "TOOL_QA_TASK"}:
        return run_tool_developer_task(task, emp)
    if task.status == "qa_pending" and emp.role == "QA Engineer" and task.task_type == "TOOL_QA_TASK":
        return run_tool_qa_task(task, emp)
    if task.status == "assigned" and emp.role == "CTO" and task.task_type == "TOOL_APPROVAL_TASK":
        return run_tool_approval_task(task, emp)
    if task.status == "assigned" and emp.role == "HR Manager" and task.task_type == "TOOL_ASSIGNMENT_TASK":
        return run_tool_assignment_task(task, emp)
    if task.status == "assigned" and emp.role == "Designer / UI Specialist":
        task.status = "in_progress"
        set_gate(task.project_id, "Design", "in_progress", emp.id, "Designer is preparing layout and content direction")
        f = upload_text(task.project_id, task.id, emp.id, "design-direction.txt", make_design_output(task), "ready_for_review", ["design"])
        task.result_summary = f"Design direction uploaded as F{f.id}: {f.name}"
        task.status = "done"
        emp.status = "available"
        emp.current_task_id = None
        set_gate(task.project_id, "Design", "approved", emp.id, task.result_summary)
        dev = employees_by_role("Frontend Developer") or employees_by_role("Developer")
        pm = employees_by_role("Project Manager")
        dev_task = Task(title="Build approved webpage", description=task.description, project_id=task.project_id, assigned_to=dev.id, created_by=pm.id if pm else emp.id, status="assigned", priority="high", task_type="CLIENT_TASK", acceptance_criteria=ProjectBrief.query.filter_by(project_id=task.project_id).first().acceptance_criteria)
        db.session.add(dev_task)
        db.session.commit()
        send_mail(emp.id, dev.id, "Design approved for development", task.result_summary, "GENERAL_UPDATE", dev_task.id, task.project_id, [f.id])
        return {"message": "Designer completed design gate and assigned development"}
    if task.status in {"assigned", "qa_failed"} and (task.task_type == "REPORT_TASK" or emp.role in {"Frontend Developer", "Developer", "Research Analyst"} or "Analyst" in emp.role):
        task.status = "in_progress"
        brief = project_brief(task.project_id)
        set_gate(task.project_id, "Development", "in_progress", emp.id, "Employee is producing the approved deliverable")
        send_mail(emp.id, emp.manager_id, "Task started", f"I started: {task.title}", "TASK_STARTED", task.id, task.project_id)
        content = make_deliverable(task)
        f = upload_text(task.project_id, task.id, emp.id, deliverable_filename(brief), content, "ready_for_review", ["client-output", deliverable_kind(brief)])
        task.result_summary = f"Uploaded deliverable F{f.id}: {f.name}"
        qa = employees_by_role("QA Engineer")
        if qa:
            set_gate(task.project_id, "Development", "completed", emp.id, task.result_summary)
            set_gate(task.project_id, "QA", "pending", qa.id, "Ready for strict QA")
            task.assigned_to = qa.id
            emp.status = "available"
            emp.current_task_id = None
            qa.status = "working"
            qa.current_task_id = task.id
            send_mail(emp.id, qa.id, "Ready for QA", task.result_summary, "TASK_READY_FOR_QA", task.id, task.project_id, [f.id])
        db.session.commit()
        return {"message": "Developer completed work and sent it to QA"}
    if task.status == "qa_pending" and emp.role == "QA Engineer":
        passed, issues = strict_qa(task)
        if not passed:
            task.result_summary += "\nQA failed:\n- " + "\n- ".join(issues)
            set_gate(task.project_id, "QA", "failed", emp.id, "QA rejected the output", issues)
            dev = delivery_employee_for_brief(project_brief(task.project_id), task.project_id)
            task.assigned_to = dev.id
            task.status = "qa_failed"
            emp.status = "available"
            emp.current_task_id = None
            dev.status = "working"
            dev.current_task_id = task.id
            required_fix = "Revise with substantive content for every requested section, remove placeholders, and satisfy the approved acceptance criteria."
            if deliverable_kind(project_brief(task.project_id)) == "webpage":
                required_fix = "Revise with specific copy, styling, responsive layout, and required project sections."
            send_mail(emp.id, dev.id, "QA failed", json.dumps({"issues": issues, "required_fix": required_fix}), "QA_FAILED", task.id, task.project_id)
            db.session.commit()
            return {"message": "QA failed task and returned it to developer"}
        task.result_summary += "\nQA verified acceptance criteria and approved the deliverable."
        set_gate(task.project_id, "QA", "approved", emp.id, task.result_summary)
        pm = employees_by_role("Project Manager")
        task.assigned_to = pm.id
        task.status = "assigned"
        task.task_type = "PM_REPORT_TASK"
        emp.status = "available"
        emp.current_task_id = None
        pm.status = "working"
        pm.current_task_id = task.id
        send_mail(emp.id, pm.id, "QA passed; delivery report requested", task.result_summary, "QA_PASSED", task.id, task.project_id)
        db.session.commit()
        return {"message": "QA passed task and sent it to Project Manager"}
    if task.status == "assigned" and emp.role == "Project Manager" and task.task_type == "PM_REPORT_TASK":
        set_gate(task.project_id, "CEO Review", "pending", emp.id, "Project Manager prepared final report for CEO")
        report = make_final_report(task)
        f = upload_text(task.project_id, task.id, emp.id, "final-delivery-report.txt", report, "ready_for_review", ["report"])
        ceo = employees_by_role("CEO")
        task.assigned_to = ceo.id
        task.task_type = "CEO_REVIEW_TASK"
        task.result_summary += f"\nProject Manager report uploaded as F{f.id}: {f.name}"
        emp.status = "available"
        emp.current_task_id = None
        ceo.status = "working"
        ceo.current_task_id = task.id
        send_mail(emp.id, ceo.id, "Final delivery report for approval", report, "GENERAL_UPDATE", task.id, task.project_id, [f.id])
        db.session.commit()
        return {"message": "Project Manager sent final report to CEO"}
    if task.status == "assigned" and emp.role == "CEO" and task.task_type == "CEO_REVIEW_TASK":
        passed, issues = ceo_review(task)
        if not passed:
            set_gate(task.project_id, "CEO Review", "rejected", emp.id, "CEO rejected the deliverable", issues)
            dev = delivery_employee_for_brief(project_brief(task.project_id), task.project_id)
            task.assigned_to = dev.id
            task.status = "qa_failed"
            task.result_summary += "\nCEO rejected:\n- " + "\n- ".join(issues)
            emp.status = "available"
            emp.current_task_id = None
            dev.status = "working"
            dev.current_task_id = task.id
            send_mail(emp.id, dev.id, "CEO requested revision", "\n".join(issues), "QA_FAILED", task.id, task.project_id)
            db.session.commit()
            return {"message": "CEO rejected work and sent it back"}
        task.status = "done"
        emp.status = "available"
        emp.current_task_id = None
        project = Project.query.get(task.project_id)
        if project:
            project.status = "done"
            project.updated_at = now()
        set_gate(task.project_id, "CEO Review", "approved", emp.id, "CEO accepted final deliverable")
        set_gate(task.project_id, "Done", "approved", emp.id, "Final deliverable stored in Drive and accepted")
        final_text, final_file = latest_deliverable(task.project_id)
        file_line = f"\n\nFinal file: /api/projects/{task.project_id}/deliverable/download" if final_file else ""
        zip_line = f"\nProject package: /api/projects/{task.project_id}/deliverables.zip" if final_file else ""
        db.session.add(CustomerMessage(speaker="CEO", project_id=task.project_id, body=f"Your final deliverable is ready. I've attached the direct download below and packaged the customer-facing output for convenience.{file_line}{zip_line}"))
        send_mail(emp.id, employees_by_role("Project Manager").id, "Final approval complete", task.result_summary, "CEO_APPROVED", task.id, task.project_id)
        db.session.commit()
        return {"message": "CEO approved final deliverable"}
    return {"message": f"No handler for {emp.role}/{task.status}"}


def project_delivery_role(brief):
    return "Frontend Developer" if deliverable_kind(brief) == "webpage" else "Research Analyst"


def needs_external_data_tool(brief):
    text = brief_text(brief).lower()
    return any(w in text for w in ["current", "latest", "live", "web", "api", "external", "fetch", "forecast", "recent", "date-wise", "data source"])


def required_tool_name(brief):
    return "ExternalDataFetchTool" if needs_external_data_tool(brief) else None


def role_has_tool(role_name, tool_name):
    tool = Tool.query.filter_by(name=tool_name, status="approved").first()
    return bool(tool and role_name in loads(tool.assigned_roles))


def staffing_roles_for_brief(brief):
    text = brief_text(brief).lower()
    sections = loads(brief.content_requirements)
    roles = ["Project Manager", "QA Engineer"]
    if deliverable_kind(brief) == "webpage":
        roles += ["Designer / UI Specialist", "Frontend Developer"]
    else:
        roles += ["Research Analyst", "Report Writer"]
        if needs_external_data_tool(brief) or any(w in text for w in ["data", "current", "latest", "compare", "trend", "analysis", "source", "cite"]):
            roles.append("Data Researcher")
    if len(sections) >= 6 or len(text.split()) >= 90:
        roles.append("Project Coordinator")
    return roles


def role_profile(role_name):
    profiles = {
        "Research Analyst": ("Research", ["research planning", "evidence review", "structured deliverables"], "Project Manager"),
        "Report Writer": ("Research", ["clear writing", "markdown reports", "customer-ready summaries"], "Project Manager"),
        "Data Researcher": ("Research", ["external data gathering", "source validation", "data comparison"], "Project Manager"),
        "Project Coordinator": ("Delivery", ["complex task coordination", "handoff tracking", "status reporting"], "Project Manager"),
    }
    return profiles.get(role_name, ("Specialist Team", [role_name], "Project Manager"))


def staff_project(project_id, brief):
    needed = staffing_roles_for_brief(brief)
    staffed = []
    for role_name in needed:
        if role_name in {"Project Manager", "QA Engineer", "Designer / UI Specialist", "Frontend Developer"}:
            emp = employees_by_role(role_name)
        else:
            dept, specialties, manager_role = role_profile(role_name)
            emp = ensure_role_employee(role_name, dept, specialties, manager_role)
        if emp:
            staffed.append(emp)
            db.session.add(ProjectStaffing(project_id=project_id, employee_id=emp.id, role_name=role_name, action="staffed", reason="Role required by approved project brief"))
    staffed_roles = {e.role for e in staffed}
    for emp in Employee.query.filter(Employee.status != "terminated").all():
        if emp.role in {"Developer", "Frontend Developer", "Designer / UI Specialist"} and emp.role not in staffed_roles:
            db.session.add(ProjectStaffing(project_id=project_id, employee_id=emp.id, role_name=emp.role, action="released", reason="Role not suitable for this project brief"))
    db.session.commit()
    hr = employees_by_role("HR Manager")
    log("project_staffed", f"Project {project_id}: {', '.join(needed)}", hr.id if hr else None)
    return staffed


def staffed_employee(project_id, role_name):
    row = ProjectStaffing.query.filter_by(project_id=project_id, role_name=role_name, action="staffed").order_by(ProjectStaffing.id.desc()).first()
    return Employee.query.get(row.employee_id) if row else employees_by_role(role_name)


def run_tool_developer_task(task, emp):
    brief = project_brief(task.project_id)
    tool_name = required_tool_name(brief) or "ProjectSupportTool"
    tool = Tool.query.filter_by(name=tool_name).first() or Tool(name=tool_name)
    tool.description = (
        "Fetches external or current data needed by an approved project brief. "
        "The caller provides the data need, source preference, time range, location/context, and expected fields."
    )
    tool.input_schema = dumps({
        "query": "Natural-language description of the data needed.",
        "source_hint": "Optional URL, API name, or preferred source.",
        "time_range": "Required date range or recency window, if any.",
        "context": "Location, entity, customer context, or domain constraints.",
        "expected_fields": ["List of values the output should contain."],
    })
    tool.output_schema = dumps({
        "source": "Where the data came from.",
        "retrieved_at": "UTC timestamp.",
        "records": ["Structured records or observations."],
        "notes": "Limitations, assumptions, or source warnings.",
    })
    tool.function_name = "external_data_fetch"
    tool.created_by = emp.id
    tool.status = "testing"
    tool.assigned_roles = dumps([])
    db.session.add(tool)
    task.status = "qa_pending"
    task.task_type = "TOOL_QA_TASK"
    task.result_summary = f"{tool.name} registered for QA with input/output schemas."
    qa = employees_by_role("QA Engineer")
    task.assigned_to = qa.id
    emp.status = "available"
    emp.current_task_id = None
    qa.status = "working"
    qa.current_task_id = task.id
    db.session.commit()
    send_mail(emp.id, qa.id, "Tool ready for QA", task.result_summary, "TASK_READY_FOR_QA", task.id, task.project_id)
    log("tool_registered_for_qa", tool.name, emp.id)
    return {"message": f"Tool Developer registered {tool.name} and sent it to QA"}


def run_tool_qa_task(task, emp):
    brief = project_brief(task.project_id)
    tool = Tool.query.filter_by(name=required_tool_name(brief)).first()
    issues = []
    if not tool:
        issues.append("Tool was not registered.")
    elif not loads(tool.input_schema) or not loads(tool.output_schema):
        issues.append("Tool schemas are missing.")
    if issues:
        task.status = "qa_failed"
        task.result_summary += "\nTool QA failed:\n- " + "\n- ".join(issues)
        set_gate(task.project_id, "Development", "blocked", emp.id, "Required internal tool failed QA", issues)
        dev = employees_by_role("Tool Developer")
        task.assigned_to = dev.id
        emp.status = "available"
        emp.current_task_id = None
        dev.status = "working"
        dev.current_task_id = task.id
        db.session.commit()
        return {"message": "Tool QA failed and returned it to Tool Developer"}
    cto = employees_by_role("CTO")
    task.status = "assigned"
    task.task_type = "TOOL_APPROVAL_TASK"
    task.assigned_to = cto.id
    task.result_summary += "\nQA validated the tool schemas and workflow."
    emp.status = "available"
    emp.current_task_id = None
    cto.status = "working"
    cto.current_task_id = task.id
    db.session.commit()
    send_mail(emp.id, cto.id, "Tool QA passed; CTO approval requested", task.result_summary, "QA_PASSED", task.id, task.project_id)
    return {"message": "Tool QA passed and sent it to CTO"}


def run_tool_approval_task(task, emp):
    brief = project_brief(task.project_id)
    tool = Tool.query.filter_by(name=required_tool_name(brief)).first()
    if tool:
        tool.status = "approved"
    hr = employees_by_role("HR Manager")
    task.status = "assigned"
    task.task_type = "TOOL_ASSIGNMENT_TASK"
    task.assigned_to = hr.id
    task.result_summary += "\nCTO approved the tool for role assignment."
    emp.status = "available"
    emp.current_task_id = None
    hr.status = "working"
    hr.current_task_id = task.id
    db.session.commit()
    send_mail(emp.id, hr.id, "Tool approved; assign to role", task.result_summary, "TOOL_APPROVED", task.id, task.project_id)
    return {"message": "CTO approved tool and sent it to HR"}


def run_tool_assignment_task(task, emp):
    brief = project_brief(task.project_id)
    assignee = delivery_employee_for_brief(brief, task.project_id)
    role_name = assignee.role if assignee else project_delivery_role(brief)
    if deliverable_kind(brief) == "webpage":
        assignee = employees_by_role("Designer / UI Specialist")
        next_title = "Create webpage design direction"
        next_type = "DESIGN_TASK"
    else:
        next_title = f"Prepare {deliverable_filename(brief)}"
        next_type = "REPORT_TASK"
    tool = Tool.query.filter_by(name=required_tool_name(brief)).first()
    if tool:
        roles = set(loads(tool.assigned_roles))
        roles.add(role_name)
        tool.assigned_roles = dumps(sorted(roles))
        db.session.add(ToolRolePermission(tool_id=tool.id, role_name=role_name))
    task.status = "done"
    emp.status = "available"
    emp.current_task_id = None
    delivery_task = Task(
        title=next_title,
        description=brief.client_request,
        project_id=task.project_id,
        assigned_to=assignee.id,
        created_by=emp.id,
        status="assigned",
        priority="high",
        task_type=next_type,
        acceptance_criteria=brief.acceptance_criteria,
    )
    db.session.add(delivery_task)
    db.session.flush()
    assignee.status = "working"
    assignee.current_task_id = delivery_task.id
    set_gate(task.project_id, "Development", "pending", emp.id, f"{tool.name if tool else 'Required tool'} assigned to {role_name}; delivery can begin")
    db.session.commit()
    send_mail(emp.id, assignee.id, "Required tool assigned; delivery task ready", f"{tool.name if tool else 'Tool'} is now available for this role.", "GENERAL_UPDATE", delivery_task.id, task.project_id, [tool.id] if tool else [])
    return {"message": "HR assigned the tool and created delivery task"}


def runnable_tasks():
    return Task.query.filter(Task.status.in_(["assigned", "qa_pending", "qa_failed"])).count()


def runtime_loop(app):
    with app.app_context():
        log("runtime_worker_started", "Automatic company runtime is running")
    while app.config.get("RUNNING", False):
        with app.app_context():
            if runnable_tasks():
                run_tick()
            else:
                app.config["RUNNING"] = False
                log("runtime_worker_idle", "No runnable tasks remain; runtime stopped")
                break
        time.sleep(float(os.getenv("RUNTIME_TICK_SECONDS", "2")))


def ensure_runtime(app):
    global WORKER_THREAD
    with RUNTIME_LOCK:
        app.config["RUNNING"] = True
        if WORKER_THREAD and WORKER_THREAD.is_alive():
            return
        WORKER_THREAD = threading.Thread(target=runtime_loop, args=(app,), daemon=True)
        WORKER_THREAD.start()


def score_requirements(text):
    t = (text or "").lower()
    kind = deliverable_kind(t)
    score = 0
    questions = []
    assumptions = []
    goal_words = ["goal", "purpose", "so that", "to ", "study", "analyze", "analysis", "compare", "explain", "focused on"]
    audience_words = ["audience", "reader", "user", "customer", "client", "for ", "location", "city", "focused on"]
    deliverable_words = [".md", ".html", ".txt", ".json", ".csv", "markdown", "html", "report", "document", "file", "deliverable", "webpage", "website"]
    style_words = ["clear", "readable", "concise", "detailed", "executive", "technical", "modern", "friendly", "corporate", "playful", "luxury"]
    tech_words = ["date", "range", "past", "future", "forecast", "responsive", "api", "csv", "json", "html", "css", "js", "markdown", "data"]
    criteria_words = ["include", "includes", "criteria", "success", "must", "required", "sections", "conclusion", "observations", "breakdown", "comparison"]
    category_questions = {
        "business_goal": "What is the purpose or business goal of this work?",
        "target_audience": "Who is the audience or what context/location should it focus on?",
        "deliverables": "What exact output file or format should be delivered?",
        "style_direction": "What tone or style should the output use?",
        "technical_requirements": "What technical constraints, data range, inputs, or output constraints are required?",
        "acceptance_criteria": "What sections and success criteria must be present?",
    }
    categories = [
        ("business_goal", 20, goal_words, category_questions["business_goal"]),
        ("target_audience", 15, audience_words, category_questions["target_audience"]),
        ("deliverables", 20, deliverable_words, category_questions["deliverables"]),
        ("style_direction", 15, style_words, category_questions["style_direction"]),
        ("technical_requirements", 15, tech_words, category_questions["technical_requirements"]),
        ("acceptance_criteria", 15, criteria_words, category_questions["acceptance_criteria"]),
    ]
    found = {}
    for key, weight, words, question in categories:
        ok = any(w in t for w in words)
        found[key] = ok
        if ok:
            score += weight
        else:
            questions.append(question)
    if 60 <= score <= 80:
        assumptions.append("Proceeding with documented assumptions because the request is partly complete.")
    return min(score, 100), questions[:8], assumptions, found


def extract_sentence(text, markers):
    parts = re.split(r"(?<=[.!?])\s+|\n+", text or "")
    for part in parts:
        lower = part.lower()
        if any(marker in lower for marker in markers):
            return part.strip(" -")
    return ""


def extract_requested_sections(text):
    cleaned = (text or "").replace("\r", "\n")
    sections = []
    for line in cleaned.split("\n"):
        item = line.strip(" -*\t")
        if item and len(item) < 90 and not item.lower().startswith(("thanks", "no ", "the success", "it will include")):
            sections.append(item)
    include_match = re.search(r"(?:include|includes|will include|should have|should include|must have|sections?:)(.*?)(?:\.|$)", text or "", re.I | re.S)
    if include_match:
        fragment = include_match.group(1)
        for item in re.split(r",|;|\band\b", fragment):
            item = item.strip(" .:-\n\t")
            if 3 < len(item) < 90:
                sections.append(item)
    seen = set()
    result = []
    for section in sections:
        key = section.lower()
        if key not in seen:
            seen.add(key)
            result.append(section)
    return result[:10]


def build_project_brief(project_id, request_text, score, questions, assumptions):
    t = (request_text or "").lower()
    kind = deliverable_kind(t)
    ext = requested_extension(t)
    sections = extract_requested_sections(request_text)
    if kind == "webpage":
        deliverables = [requested_filename(t) or "HTML webpage"]
    else:
        deliverables = [requested_filename(t) or f"{ext} written deliverable"]
    tech = [f"Output format: {ext}"]
    if kind == "webpage":
        tech.append("HTML")
        if "css" in t or "responsive" in t:
            tech.append("CSS/responsive layout")
        if "js" in t or "javascript" in t:
            tech.append("JavaScript if needed")
    if kind == "webpage":
        criteria = [
            "Matches approved project brief",
            "Specific, non-generic copy",
            "Responsive layout",
            "Meaningful CTA",
            "No obvious placeholder content",
            f"Footer year is {datetime.utcnow().year}",
        ]
    else:
        criteria = ["Matches approved project brief", f"Uses requested output format ({ext})", "Includes requested sections", "Clear observations and conclusion"]
    criteria.extend([f"Includes section: {s}" for s in sections])
    return ProjectBrief(
        project_id=project_id,
        client_request=request_text,
        business_goal=extract_sentence(request_text, ["goal", "purpose", "focused on", "study", "analyze"]) or "Produce the requested deliverable",
        target_audience=extract_sentence(request_text, ["audience", "reader", "for ", "location", "focus"]) or "",
        deliverables=dumps(deliverables),
        style_direction=extract_sentence(request_text, ["clear", "readable", "concise", "detailed", "modern", "friendly", "technical"]) or ("Modern, polished" if kind == "webpage" else "Clear and readable"),
        technical_requirements=dumps(tech),
        content_requirements=dumps(sections or (["Hero", "benefits", "CTA", "footer"] if kind == "webpage" else ["Summary", "Details", "Observations", "Conclusion"])),
        asset_requirements=dumps([] if kind != "webpage" else ["Use gradients/icons/placeholders only if no assets are provided"]),
        acceptance_criteria=dumps(criteria),
        assumptions=dumps(assumptions),
        open_questions=dumps(questions),
        requirement_score=score,
        approved_by_customer=score >= 60,
    )


def intake_response(request_text):
    score, questions, assumptions, _ = score_requirements(request_text)
    if score < 60:
        return {"status": "needs_clarification", "questions": questions, "requirement_score": score}
    brief = build_project_brief(None, request_text, score, questions, assumptions).dict()
    return {"status": "ready", "project_brief": brief}


def set_gate(project_id, stage, status, owner_id=None, notes="", issues=None):
    gate = QualityGate.query.filter_by(project_id=project_id, stage=stage).first()
    if not gate:
        gate = QualityGate(project_id=project_id, stage=stage)
        db.session.add(gate)
    gate.status = status
    gate.owner_id = owner_id
    gate.notes = notes
    gate.issues = dumps(issues)
    gate.updated_at = now()
    db.session.commit()


def project_brief(project_id):
    return ProjectBrief.query.filter_by(project_id=project_id).first()


def make_design_output(task):
    brief = project_brief(task.project_id)
    criteria = loads(brief.acceptance_criteria) if brief else []
    sections = loads(brief.content_requirements) if brief else ["Hero", "Benefits", "CTA", "Footer"]
    return "\n".join([
        "Design Direction",
        f"Project: {Project.query.get(task.project_id).title if task.project_id else task.title}",
        f"Style: {brief.style_direction if brief else 'Modern, polished, responsive'}",
        f"Sections: {', '.join(sections)}",
        "Layout: full-width hero, benefit grid, optional example/detail panel if requested, CTA band, footer.",
        "Quality bar: specific copy, responsive CSS, meaningful buttons, no placeholder sections.",
        "Acceptance criteria:",
        *[f"- {c}" for c in criteria],
    ])


def latest_drive_text(project_id, name):
    file = DriveFile.query.filter_by(project_id=project_id, name=name).order_by(DriveFile.id.desc()).first()
    if not file:
        return "", None
    try:
        return Path(file.path).read_text(encoding="utf-8", errors="ignore"), file
    except OSError:
        return "", file


def make_final_report(task):
    brief = project_brief(task.project_id)
    content, file = latest_deliverable(task.project_id)
    gates = QualityGate.query.filter_by(project_id=task.project_id).order_by(QualityGate.id).all()
    return "\n".join([
        "Final Delivery Report",
        f"Project: {Project.query.get(task.project_id).title if task.project_id else task.title}",
        f"Brief score: {brief.requirement_score if brief else 'missing'}",
        f"Deliverable: F{file.id} {file.name}" if file else "Deliverable: missing",
        f"Output size: {len(content)} characters",
        "Quality gates:",
        *[f"- {g.stage}: {g.status} ({g.notes})" for g in gates],
        "Recommendation: approve if CEO agrees the output is client-ready.",
    ])


def assign_task(task, employee_id, status="assigned"):
    old_emp = Employee.query.get(task.assigned_to) if task.assigned_to else None
    if old_emp and old_emp.current_task_id == task.id:
        old_emp.current_task_id = None
    task.assigned_to = employee_id
    task.status = status
    task.updated_at = now()
    emp = Employee.query.get(employee_id)
    if emp:
        emp.current_task_id = task.id
        emp.status = "working"
    db.session.commit()


def make_deliverable(task):
    brief = project_brief(task.project_id)
    kind = deliverable_kind(brief or task.description)
    if kind == "markdown":
        return make_markdown_report(task, brief)
    brief_text = json.dumps(brief.dict(), indent=2) if brief else task.description
    design_text, _ = latest_drive_text(task.project_id, "design-direction.txt")
    prompt = [{"role": "system", "content": f"You are a senior frontend developer. Do not mention AI. Return only complete responsive HTML with embedded CSS. Use specific copy, meaningful CTA, required sections, and footer year {datetime.utcnow().year}."}, {"role": "user", "content": f"Project brief:\n{brief_text}\n\nDesign direction:\n{design_text}\n\nBuild the final page."}]
    html = LLMClient().chat(os.getenv("OLLAMA_MODEL", "llama3.2:3b"), prompt, 0.4)
    if not strong_html(html, brief):
        html = fallback_landing_page(task, brief)
    return html


def make_markdown_report(task, brief):
    prompt = [
        {"role": "system", "content": "You are a practical research analyst. Return only a complete Markdown report. Do not create HTML. Do not mention AI. Do not use placeholders, TODOs, or say sections still need source material. Every requested section must contain substantive analysis."},
        {"role": "user", "content": f"Project brief:\n{json.dumps(brief.dict(), indent=2) if brief else task.description}\n\nCreate the requested report. Include an executive summary, concrete rankings or comparisons when requested, and useful conclusions. If the brief asks for references, include a References section with source names or URLs known from the available context."},
    ]
    md = LLMClient().chat(os.getenv("OLLAMA_MODEL", "llama3.2:3b"), prompt, 0.3)
    if not md.strip().startswith("#") or "<html" in md.lower():
        sections = loads(brief.content_requirements) if brief else ["Summary", "Details", "Observations", "Conclusion"]
        md = "# " + (Project.query.get(task.project_id).title if task.project_id else "Report") + "\n\n"
        md += "## Delivery Blocked\nThe report generator did not produce a usable Markdown report. This deliverable must be revised before QA can pass it.\n\n"
        md += "## Approved Request\n" + task.description + "\n\n"
        for section in sections:
            md += f"## {section}\n- Pending substantive content.\n\n"
    return md


def fallback_landing_page(task, brief):
    year = datetime.utcnow().year
    title = Project.query.get(task.project_id).title if task.project_id else task.title
    audience = brief.target_audience if brief and brief.target_audience else "the intended audience"
    goal = brief.business_goal if brief and brief.business_goal else "help visitors understand the offer and take action"
    request = (brief.client_request if brief else task.description).lower()
    example_title = "Interactive example" if "chatbot" in request else "How it works"
    example_copy = "A short guided example shows how the experience works for a visitor." if "chatbot" in request else "A concise explanation turns the request into clear customer value."
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title}</title>
  <style>
    body{{margin:0;font-family:Arial,sans-serif;color:#16202a;background:#f6f8fb;line-height:1.5}}
    header,section,footer{{padding:56px 8vw}} .hero{{background:#0f766e;color:white;display:grid;gap:24px;grid-template-columns:1.2fr .8fr;align-items:center}}
    h1{{font-size:clamp(34px,6vw,68px);line-height:1;margin:0}} h2{{font-size:30px;margin:0 0 16px}} p{{font-size:18px}}
    .cta,.card button{{background:#facc15;color:#17202a;border:0;border-radius:8px;padding:14px 18px;font-weight:800}}
    .grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:18px}} .card{{background:white;border:1px solid #d8e0e8;border-radius:8px;padding:22px;box-shadow:0 10px 24px #10203018}}
    .detail{{background:white;color:#17202a;border-radius:8px;padding:22px}} .chat{{display:grid;gap:10px}} .bubble{{padding:12px;border-radius:8px;background:#e7f5f3}}
    footer{{background:#111827;color:#cbd5e1}} @media(max-width:800px){{.hero,.grid{{grid-template-columns:1fr}} header,section,footer{{padding:36px 22px}}}}
  </style>
</head>
<body>
  <header class="hero">
    <div><h1>{title}</h1><p>Give {audience} a focused page that explains the value clearly and moves visitors toward the next step.</p><button class="cta">Get started</button></div>
    <div class="detail"><h2>{example_title}</h2><div class="chat"><div class="bubble">Visitor need</div><div class="bubble">{example_copy}</div></div></div>
  </header>
  <section><h2>Built for the business goal</h2><p>{goal} with clear copy, guided actions, and a focused conversion path.</p></section>
  <section class="grid"><div class="card"><h2>Clear positioning</h2><p>Explain the offer in language specific to the approved brief.</p></div><div class="card"><h2>Practical benefits</h2><p>Show why the audience should care and what outcome they can expect.</p></div><div class="card"><h2>Meaningful CTA</h2><p>Move visitors from interest to the next action.</p></div></section>
  <section><h2>Ready on every screen</h2><p>The layout adapts from desktop to mobile with readable sections, meaningful buttons, and specific launch-ready content.</p><button class="cta">Request details</button></section>
  <footer>&copy; {year} {title}. Built for responsive customer-facing launch.</footer>
</body>
</html>"""


def strong_html(html, brief=None):
    h = (html or "").lower()
    year = str(datetime.utcnow().year)
    required = ["<html", "<style", "@media", "cta", year]
    if brief and "chatbot" in (brief.client_request or "").lower():
        required.append("chatbot")
    weak = ["lorem ipsum", "placeholder", "todo", "your company"]
    return len(h) > 1200 and all(x in h for x in required) and not any(x in h for x in weak)


def strict_qa(task):
    brief = project_brief(task.project_id)
    content, file = latest_deliverable(task.project_id)
    kind = deliverable_kind(brief or task.description)
    issues = []
    if not brief:
        issues.append("No structured project brief found.")
    if not file:
        issues.append("No final deliverable file found.")
    if kind == "webpage":
        html = content
        if "<style" not in html.lower():
            issues.append("No CSS implementation found.")
        if "@media" not in html.lower() and "viewport" not in html.lower():
            issues.append("No responsive design verification.")
        if "chatbot" in (brief.client_request or "").lower() and "chatbot" not in html.lower():
            issues.append("No clear chatbot UI section.")
        if str(datetime.utcnow().year) not in html:
            issues.append("Footer year is not current.")
        if any(w in html.lower() for w in ["lorem ipsum", "placeholder", "your company", "generic"]):
            issues.append("Page copy looks generic or contains placeholder content.")
        if "button" not in html.lower() and "href" not in html.lower():
            issues.append("No meaningful CTA button or link found.")
        if len(html) < 1200:
            issues.append("Final output is too thin to be a professional customer-facing page.")
    else:
        lower = content.lower()
        banned = [
            "should be completed with the required source material",
            "pending substantive content",
            "delivery blocked",
            "todo",
            "placeholder",
            "lorem ipsum",
            "prepared from the approved project brief",
        ]
        if any(term in lower for term in banned):
            issues.append("Deliverable contains placeholder or unfinished content.")
        expected_ext = requested_extension(brief)
        if file and expected_ext and not file.name.lower().endswith(expected_ext):
            issues.append(f"Deliverable must use the requested {expected_ext} format.")
        if expected_ext == ".md" and not content.strip().startswith("#"):
            issues.append("Markdown deliverable needs a heading.")
        for section in loads(brief.content_requirements):
            if section and section.lower() not in lower:
                issues.append(f"Missing requested section/content: {section}")
        if "<html" in lower:
            issues.append("Report output contains unrelated webpage content.")
        if len(content.strip()) < 250:
            issues.append("Deliverable is too thin for the approved brief.")
        words = re.findall(r"[a-zA-Z]{4,}", content)
        if len(words) < max(250, 35 * len(loads(brief.content_requirements))):
            issues.append("Deliverable does not contain enough substantive written analysis for the approved brief.")
    return not issues, issues


def ceo_review(task):
    brief = project_brief(task.project_id)
    content, file = latest_deliverable(task.project_id)
    kind = deliverable_kind(brief or task.description)
    issues = []
    if kind == "webpage" and not strong_html(content, brief):
        issues.append("Deliverable does not clear the CEO quality bar for a polished customer-facing page.")
    elif brief and brief.client_request:
        lower = content.lower()
        if any(term in lower for term in ["pending substantive content", "delivery blocked", "should be completed with the required source material", "placeholder", "todo"]):
            issues.append("The deliverable still contains unfinished placeholder text.")
        request_terms = [w for w in brief.client_request.lower().replace(".", " ").split() if len(w) > 6][:4]
        if request_terms and not any(w in content.lower() for w in request_terms):
            issues.append("The work does not clearly match the client request.")
        expected_ext = requested_extension(brief)
        if file and expected_ext and not file.name.lower().endswith(expected_ext):
            issues.append("The final file format does not match the approved brief.")
    return not issues, issues


def ensure_role_employee(role_name, department, specialties, manager_role):
    existing = employees_by_role(role_name)
    if existing:
        return existing
    manager = employees_by_role(manager_role)
    role = Role.query.filter_by(role_name=role_name).first() or Role(role_name=role_name)
    role.default_prompt = f"You are the company's {role_name}. Speak like a real employee and produce work from the approved brief."
    role.responsibilities = dumps(specialties)
    role.allowed_tools = dumps(["MailTool", "TaskTool", "DriveTool", "ReportTool", "WebSearchTool"])
    role.reporting_to = manager_role
    role.success_criteria = dumps(["Deliverable matches the approved brief", "Output passes QA"])
    db.session.add(role)
    db.session.flush()
    used_names = {e.name for e in Employee.query.all()}
    name = next((n for n in NAME_POOL if n not in used_names), f"{role_name} {Employee.query.count() + 1}")
    employee = Employee(
        name=name,
        role=role_name,
        department=department,
        manager_id=manager.id if manager else None,
        system_prompt=role.default_prompt,
        allowed_tools=role.allowed_tools,
        status="available",
        experience_level="Mid-level",
        specialties=dumps(specialties),
        personality="clear, practical, detail-oriented",
        work_style="checks source data and writes concise reports",
        avatar_color=AVATAR_COLORS[Employee.query.count() % len(AVATAR_COLORS)],
    )
    db.session.add(employee)
    db.session.commit()
    hr = employees_by_role("HR Manager")
    log("employee_hired", f"HR created {role_name} role and hired {employee.name}", hr.id if hr else None)
    return employee


def delivery_employee_for_brief(brief, project_id=None):
    kind = deliverable_kind(brief)
    if kind == "webpage":
        return (staffed_employee(project_id, "Frontend Developer") if project_id else employees_by_role("Frontend Developer")) or employees_by_role("Developer")
    if project_id:
        return staffed_employee(project_id, "Report Writer") or staffed_employee(project_id, "Research Analyst")
    return ensure_role_employee("Report Writer", "Research", ["clear writing", "markdown reports", "customer-ready summaries"], "Project Manager")


def create_project_from_request(title, description):
    ceo = employees_by_role("CEO")
    ba = employees_by_role("Client Success Manager / Business Analyst")
    pm = employees_by_role("Project Manager")
    designer = employees_by_role("Designer / UI Specialist")
    score, questions, assumptions, _ = score_requirements(description)
    if score < 60:
        raise ValueError("Project requirements are incomplete.")
    p = Project(title=title, description=description)
    db.session.add(p)
    db.session.flush()
    brief = build_project_brief(p.id, description, score, questions, assumptions)
    kind = deliverable_kind(brief)
    db.session.add(brief)
    db.session.flush()
    for stage in GATE_STAGES:
        db.session.add(QualityGate(project_id=p.id, stage=stage, status="pending"))
    db.session.commit()
    staff_project(p.id, brief)
    set_gate(p.id, "Requirements", "approved", ba.id if ba else ceo.id, f"Requirement score {score}. Brief approved for execution.")
    if kind != "webpage":
        set_gate(p.id, "Design", "skipped", pm.id if pm else ceo.id, "No visual/UI design gate required for this deliverable.")
    plan = "\n".join([
        "Project Plan",
        "1. Business Analyst confirmed the brief and acceptance criteria.",
        "2. Required specialist prepares the deliverable from the approved brief.",
        "3. QA tests the output against the brief and acceptance criteria.",
        "4. Project Manager prepares a final delivery report.",
        "5. CEO reviews the manager report and replies to the customer.",
    ])
    upload_text(p.id, None, pm.id if pm else ceo.id, "project-plan.txt", plan, "approved", ["plan"])
    upload_text(p.id, None, ba.id if ba else ceo.id, "project-brief.json", json.dumps(brief.dict(), indent=2), "approved", ["brief"])
    send_mail(ba.id if ba else ceo.id, ceo.id, "Requirements approved", f"Brief score: {score}. Project can proceed.", "GENERAL_UPDATE", project_id=p.id)
    required_tool = required_tool_name(brief)
    delivery_role = project_delivery_role(brief)
    if required_tool and not role_has_tool(delivery_role, required_tool):
        tool_dev = employees_by_role("Tool Developer")
        t = Task(
            title=f"Build required tool: {required_tool}",
            description=f"Approved brief requires external/current data support before delivery can proceed.\n\n{description}",
            project_id=p.id,
            assigned_to=tool_dev.id,
            created_by=pm.id if pm else ceo.id,
            status="assigned",
            priority="high",
            task_type="INTERNAL_TOOL_TASK",
            acceptance_criteria=dumps(["Tool has input schema", "Tool has output schema", "QA validates tool", "CTO approves tool", "HR assigns tool to required role"]),
        )
        db.session.add(t)
        db.session.commit()
        tool_dev.status = "working"
        tool_dev.current_task_id = t.id
        db.session.commit()
        set_gate(p.id, "Development", "blocked", tool_dev.id, f"Waiting for {required_tool} to be built, tested, approved, and assigned.")
        send_mail(pm.id if pm else ceo.id, tool_dev.id, "Internal tool required", t.description, "TOOL_REQUEST", t.id, p.id)
        log("tool_workflow_started", required_tool, tool_dev.id)
        return p
    if kind == "webpage":
        assignee = designer
        title = "Create webpage design direction"
        task_type = "DESIGN_TASK"
    else:
        assignee = delivery_employee_for_brief(brief, p.id)
        title = f"Prepare {deliverable_filename(brief)}"
        task_type = "REPORT_TASK"
    t = Task(title=title, description=description, project_id=p.id, assigned_to=assignee.id, created_by=pm.id if pm else ceo.id, status="assigned", priority="high", task_type=task_type, acceptance_criteria=brief.acceptance_criteria)
    db.session.add(t)
    db.session.commit()
    assignee.status = "working"
    assignee.current_task_id = t.id
    db.session.commit()
    send_mail(pm.id if pm else ceo.id, assignee.id, "Task assigned", "Create the deliverable from the approved project brief.", "GENERAL_UPDATE", t.id, p.id)
    log("project_created", title, ceo.id)
    return p


def seed():
    tools = ["MailTool", "TaskTool", "DriveTool", "WebSearchTool", "CodeTool", "ReportTool", "EmployeeTool"]
    tool_specs = {
        "MailTool": ("Send internal mail and trigger workflow state changes.", {"to_employee_id": "Employee id", "subject": "Mail subject", "body": "Message body", "mail_type": "Workflow mail type", "related_task_id": "Optional task id"}, {"mail_id": "Created mail id", "status_effect": "Any task status change"}),
        "TaskTool": ("Create, assign, and update internal work items.", {"title": "Task title", "description": "Task instructions", "assigned_to": "Employee id", "status": "Task status", "acceptance_criteria": ["Criteria strings"]}, {"task_id": "Created or updated task id", "status": "Current status"}),
        "DriveTool": ("Store, version, and retrieve company files by reference.", {"name": "File name", "content": "File content", "project_id": "Project id", "task_id": "Optional task id", "status": "File status"}, {"file_id": "Drive file id", "download_url": "Download endpoint"}),
        "WebSearchTool": ("Find web references for research and validation.", {"query": "Search query", "recency": "Optional recency filter", "domains": ["Optional allowed domains"]}, {"results": ["Search result summaries and URLs"]}),
        "CodeTool": ("Create or inspect code and implementation artifacts.", {"language": "Programming language", "requirements": "Implementation requirements", "files": ["Optional file references"]}, {"summary": "Implementation summary", "files": ["Created or changed files"]}),
        "ReportTool": ("Produce structured reports from project context and evidence.", {"brief_id": "Project brief id", "sections": ["Required sections"], "format": "Requested output format"}, {"report_file_id": "Drive file id", "summary": "Report summary"}),
        "EmployeeTool": ("Create roles, hire employees, and assign tools to roles.", {"role_name": "Role to create or update", "specialties": ["Role specialties"], "manager_role": "Reporting role", "allowed_tools": ["Tool names"]}, {"employee_id": "Created employee id", "role_name": "Assigned role"}),
    }
    role_defs = [
        ("CEO", "Executive", None, ["MailTool", "TaskTool", "ReportTool", "EmployeeTool"], ["final approval", "client happiness"]),
        ("Client Success Manager / Business Analyst", "Client Success", "CEO", ["MailTool", "TaskTool", "ReportTool"], ["requirements intake", "acceptance criteria"]),
        ("HR Manager", "People", "CEO", ["MailTool", "EmployeeTool"], ["hiring", "role assignment"]),
        ("CTO", "Engineering", "CEO", tools, ["architecture", "technical quality"]),
        ("Project Manager", "Delivery", "CEO", ["MailTool", "TaskTool", "ReportTool"], ["planning", "delivery tracking"]),
        ("Tool Developer", "Engineering", "CTO", tools, ["internal tools", "schemas"]),
        ("Designer / UI Specialist", "Design", "Project Manager", ["MailTool", "TaskTool", "DriveTool", "ReportTool"], ["layout", "visual direction", "responsive UI"]),
        ("Frontend Developer", "Engineering", "CTO", ["MailTool", "TaskTool", "DriveTool", "CodeTool"], ["HTML", "CSS", "JavaScript", "responsive UI"]),
        ("Developer", "Engineering", "CTO", ["MailTool", "TaskTool", "DriveTool", "CodeTool"], ["implementation", "bug fixes"]),
        ("QA Engineer", "Quality", "CTO", ["MailTool", "TaskTool", "DriveTool", "ReportTool"], ["strict QA", "acceptance criteria"]),
    ]
    for role, dept, reports_to, allowed, specialties in role_defs:
        r = Role.query.filter_by(role_name=role).first() or Role(role_name=role)
        r.default_prompt = f"You are the company's {role}. Speak like an employee. Never call colleagues AI agents."
        r.responsibilities = dumps(specialties)
        r.allowed_tools = dumps(allowed)
        r.reporting_to = reports_to or ""
        r.success_criteria = dumps(["Work meets quality gates", "Updates are clear and specific"])
        db.session.add(r)
    db.session.commit()
    employees = {e.role: e for e in Employee.query.all()}
    for idx, (role, dept, reports_to, allowed, specialties) in enumerate(role_defs):
        mgr = employees.get(reports_to) or Employee.query.filter_by(role=reports_to).first()
        e = employees.get(role) or Employee(role=role)
        if e.name == role or not e.name:
            e.name = NAME_POOL[idx % len(NAME_POOL)]
        e.department = dept
        e.manager_id = mgr.id if mgr else None
        e.system_prompt = Role.query.filter_by(role_name=role).first().default_prompt
        e.allowed_tools = dumps(allowed)
        e.experience_level = "Senior" if role in {"CEO", "CTO", "Project Manager"} else "Mid-level"
        e.specialties = dumps(specialties)
        e.personality = "clear, practical, detail-oriented"
        e.work_style = "asks questions before building" if role in {"Client Success Manager / Business Analyst", "Designer / UI Specialist", "QA Engineer"} else "documents decisions and hands off clearly"
        e.avatar_color = AVATAR_COLORS[idx % len(AVATAR_COLORS)]
        e.status = "available" if e.status in {"active", "", None} else e.status
        db.session.add(e)
        db.session.flush()
        employees[role] = e
    for t in tools:
        tool = Tool.query.filter_by(name=t).first() or Tool(name=t)
        desc, input_schema, output_schema = tool_specs[t]
        tool.description = desc
        tool.input_schema = dumps(input_schema)
        tool.output_schema = dumps(output_schema)
        tool.function_name = t.lower()
        tool.assigned_roles = dumps([r[0] for r in role_defs])
        db.session.add(tool)
    db.session.commit()
    log("company_seeded", "Initial roles, employees, and tools created")


def crud(model):
    return {
        "list": lambda: jsonify([x.dict() for x in model.query.order_by(model.id.desc()).all()]),
        "get": lambda id: jsonify(model.query.get_or_404(id).dict()),
    }


def patch_obj(model, id):
    obj = model.query.get_or_404(id)
    for k, v in (request.get_json(silent=True) or {}).items():
        if hasattr(obj, k):
            setattr(obj, k, dumps(v) if isinstance(v, (list, dict)) else v)
    if hasattr(obj, "updated_at"):
        obj.updated_at = now()
    db.session.commit()
    return jsonify(obj.dict())


def create_obj(model):
    data = request.get_json(silent=True) or {}
    obj = model(**{k: dumps(v) if isinstance(v, (list, dict)) else v for k, v in data.items() if hasattr(model, k)})
    db.session.add(obj)
    db.session.commit()
    log(f"{model.__name__.lower()}_created", str(obj.id))
    return jsonify(obj.dict()), 201


def routes(app):
    @app.get("/")
    @app.get("/chat")
    @app.get("/dashboard")
    @app.get("/org")
    @app.get("/tasks")
    @app.get("/mail")
    @app.get("/drive")
    @app.get("/tools")
    @app.get("/activity")
    def index():
        return render_template("index.html", statuses=TASK_STATUSES)

    for name, model in {"employees": Employee, "roles": Role, "tasks": Task, "mail": Mail, "files": DriveFile, "tools": Tool}.items():
        c = crud(model)
        app.add_url_rule(f"/api/{name}", f"{name}_list", c["list"], methods=["GET"])
        app.add_url_rule(f"/api/{name}", f"{name}_create", lambda model=model: create_obj(model), methods=["POST"])

    app.add_url_rule("/api/employees/<int:id>", "employee_get", crud(Employee)["get"])
    app.add_url_rule("/api/employees/<int:id>", "employee_patch", lambda id: patch_obj(Employee, id), methods=["PATCH"])
    app.add_url_rule("/api/roles/<int:id>", "role_patch", lambda id: patch_obj(Role, id), methods=["PATCH"])
    app.add_url_rule("/api/tasks/<int:id>", "task_get", crud(Task)["get"])
    app.add_url_rule("/api/tasks/<int:id>", "task_patch", lambda id: patch_obj(Task, id), methods=["PATCH"])
    app.add_url_rule("/api/tools/<int:id>", "tool_patch", lambda id: patch_obj(Tool, id), methods=["PATCH"])
    app.add_url_rule("/api/files/<int:id>", "file_patch", lambda id: patch_obj(DriveFile, id), methods=["PATCH"])

    @app.get("/api/projects")
    def projects():
        return jsonify([p.dict() for p in Project.query.order_by(Project.id.desc()).all()])

    @app.post("/api/projects/intake")
    def project_intake():
        data = request.get_json(silent=True) or {}
        return jsonify(intake_response(data.get("request", "")))

    @app.post("/api/projects")
    def new_project():
        data = request.get_json(silent=True) or {}
        description = data.get("description") or data.get("request") or ""
        intake = intake_response(description)
        if intake["status"] != "ready":
            return jsonify(intake), 422
        p = create_project_from_request(data.get("title") or infer_project_title(description), description)
        ensure_runtime(app)
        return jsonify(p.dict()), 201

    @app.get("/api/briefs")
    def briefs():
        return jsonify([b.dict() for b in ProjectBrief.query.order_by(ProjectBrief.id.desc()).all()])

    @app.get("/api/projects/<int:id>/brief")
    def project_brief_api(id):
        b = ProjectBrief.query.filter_by(project_id=id).first_or_404()
        return jsonify(b.dict())

    @app.get("/api/projects/<int:id>/gates")
    def project_gates(id):
        return jsonify([g.dict() for g in QualityGate.query.filter_by(project_id=id).order_by(QualityGate.id).all()])

    @app.get("/api/gates")
    def gates():
        return jsonify([g.dict() for g in QualityGate.query.order_by(QualityGate.id.desc()).all()])

    @app.get("/api/staffing")
    def staffing():
        project_id = request.args.get("project_id", type=int)
        q = ProjectStaffing.query
        if project_id:
            q = q.filter_by(project_id=project_id)
        return jsonify([s.dict() for s in q.order_by(ProjectStaffing.id.desc()).all()])

    @app.post("/api/hr/hire")
    def hr_hire():
        d = request.get_json(silent=True) or {}
        role_name = d.get("role") or d.get("role_name")
        if not role_name:
            return jsonify(error="role is required"), 400
        hr = employees_by_role("HR Manager")
        manager_role = d.get("manager_role") or d.get("reporting_to") or "Project Manager"
        manager = employees_by_role(manager_role)
        allowed = d.get("allowed_tools") or ["MailTool", "TaskTool", "DriveTool", "ReportTool"]
        specialties = d.get("specialties") or [role_name]
        role = Role.query.filter_by(role_name=role_name).first() or Role(role_name=role_name)
        role.default_prompt = d.get("default_prompt") or f"You are the company's {role_name}. Speak like a real employee and ask for clarity before work."
        role.responsibilities = dumps(specialties)
        role.allowed_tools = dumps(allowed)
        role.reporting_to = manager_role
        role.success_criteria = dumps(d.get("success_criteria") or ["Work clears assigned quality gates"])
        db.session.add(role)
        db.session.flush()
        used_names = {e.name for e in Employee.query.all()}
        name = d.get("name") or next((n for n in NAME_POOL if n not in used_names), f"{role_name} {Employee.query.count() + 1}")
        e = Employee(name=name, role=role_name, department=d.get("department", "Specialist Team"), manager_id=manager.id if manager else None, system_prompt=role.default_prompt, allowed_tools=dumps(allowed), status="available", experience_level=d.get("experience_level", "Mid-level"), specialties=dumps(specialties), personality=d.get("personality", "clear, practical, detail-oriented"), work_style=d.get("work_style", "asks questions before building"), avatar_color=d.get("avatar_color", AVATAR_COLORS[Employee.query.count() % len(AVATAR_COLORS)]))
        db.session.add(e)
        db.session.commit()
        log("employee_hired", f"HR hired {e.name} as {role_name}", hr.id if hr else None)
        return jsonify(e.dict()), 201

    @app.get("/api/chat")
    def chat_history():
        project_id = request.args.get("project_id", type=int)
        conversation_id = request.args.get("conversation_id", "")
        q = CustomerMessage.query
        q = q.filter_by(project_id=project_id) if project_id else q.filter(CustomerMessage.project_id.is_(None), CustomerMessage.conversation_id == conversation_id)
        return jsonify([m.dict() for m in q.order_by(CustomerMessage.id).all()])

    @app.post("/api/chat")
    def chat():
        d = request.get_json(silent=True) or {}
        msg = d.get("message", "").strip()
        conversation_id = d.get("conversation_id", "")
        project_id = d.get("project_id")
        if not msg:
            return jsonify(error="message is required"), 400
        if project_id:
            project = Project.query.get_or_404(project_id)
            db.session.add(CustomerMessage(speaker="Customer", body=msg, project_id=project.id, conversation_id=conversation_id))
            body = "I have added this to the project conversation. If this is new work, please start a new project so the team can scope it properly."
            db.session.add(CustomerMessage(speaker="CEO", body=body, project_id=project.id, conversation_id=conversation_id))
            db.session.commit()
            return jsonify(status="noted", reply=body, project=project.dict())
        intake = intake_response(msg)
        ceo = employees_by_role("CEO")
        if intake["status"] == "needs_clarification":
            db.session.add(CustomerMessage(speaker="Customer", body=msg, conversation_id=conversation_id))
            body = "Before I start the team, I need a clearer brief:\n- " + "\n- ".join(intake["questions"])
            db.session.add(CustomerMessage(speaker="CEO", body=body, conversation_id=conversation_id))
            db.session.commit()
            log("customer_clarification_requested", f"Requirement score {intake['requirement_score']}", ceo.id if ceo else None)
            return jsonify(status="needs_clarification", reply=body, questions=intake["questions"], requirement_score=intake["requirement_score"])
        p = create_project_from_request(d.get("title") or infer_project_title(msg), msg)
        db.session.add(CustomerMessage(speaker="Customer", body=msg, project_id=p.id, conversation_id=conversation_id))
        ensure_runtime(app)
        body = f"I have enough information to begin. I approved the brief for Project {p.id}, assigned the delivery team, and the company runtime is now working through the quality gates."
        db.session.add(CustomerMessage(speaker="CEO", body=body, project_id=p.id, conversation_id=conversation_id))
        db.session.commit()
        return jsonify(status="started", reply=body, project=p.dict())

    @app.get("/api/projects/<int:id>/deliverable")
    def project_deliverable(id):
        _, f = latest_deliverable(id)
        if not f:
            return jsonify(error="No final deliverable yet"), 404
        return jsonify(f.dict())

    @app.get("/api/projects/<int:id>/deliverable/download")
    def project_deliverable_download(id):
        _, f = latest_deliverable(id)
        if not f:
            return jsonify(error="No final deliverable yet"), 404
        return send_file(f.path, as_attachment=True, download_name=f.name)

    @app.get("/api/projects/<int:id>/deliverables.zip")
    def project_deliverables_zip(id):
        _, f = latest_deliverable(id)
        if not f:
            return jsonify(error="No final deliverable yet"), 404
        mem = BytesIO()
        with zipfile.ZipFile(mem, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(f.path, arcname=f.name)
        mem.seek(0)
        return send_file(mem, as_attachment=True, download_name=f"project-{id}-deliverable.zip", mimetype="application/zip")

    @app.get("/api/employees/<int:id>/inbox")
    def inbox(id):
        return jsonify([m.dict() for m in Mail.query.filter_by(to_employee_id=id).order_by(Mail.id.desc()).all()])

    @app.post("/api/mail")
    def new_mail():
        d = request.get_json(silent=True) or {}
        return jsonify(send_mail(d.get("from_employee_id"), d.get("to_employee_id"), d.get("subject", "Update"), d.get("body", ""), d.get("mail_type", "GENERAL_UPDATE"), d.get("related_task_id"), d.get("related_project_id"), d.get("attachments")).dict()), 201

    @app.post("/api/files/upload")
    def file_upload():
        if "file" in request.files:
            raw = request.files["file"]
            text = raw.read().decode("utf-8", "ignore")
            name = raw.filename
        else:
            d = request.get_json(silent=True) or {}
            text, name = d.get("content", ""), d.get("name", "upload.txt")
        body = request.get_json(silent=True) or {}
        f = upload_text(request.form.get("project_id") or body.get("project_id"), request.form.get("task_id") or body.get("task_id"), request.form.get("uploaded_by_employee_id") or body.get("uploaded_by_employee_id"), name, text)
        return jsonify(f.dict()), 201

    @app.get("/api/files/<int:id>")
    def get_file(id):
        return jsonify(DriveFile.query.get_or_404(id).dict())

    @app.get("/api/files/<int:id>/download")
    def download_file(id):
        return send_file(DriveFile.query.get_or_404(id).path, as_attachment=True)

    @app.post("/api/files/<int:id>/version")
    def version_file(id):
        old = DriveFile.query.get_or_404(id)
        d = request.get_json(silent=True) or {}
        old.version += 1
        old.updated_at = now()
        path = Path(old.path)
        path.write_text(d.get("content", path.read_text(encoding="utf-8", errors="ignore")), encoding="utf-8")
        old.size = path.stat().st_size
        db.session.add(FileVersion(file_id=old.id, version=old.version, path=str(path)))
        db.session.commit()
        log("file_versioned", old.name, old.uploaded_by_employee_id)
        return jsonify(old.dict())

    @app.post("/api/files/<int:id>/share")
    def share_file(id):
        d = request.get_json(silent=True) or {}
        f = DriveFile.query.get_or_404(id)
        send_mail(d.get("from_employee_id"), d.get("to_employee_id"), f"Drive file shared: F{f.id}", f"File reference F{f.id}: {f.path}", "GENERAL_UPDATE", f.task_id, f.project_id, [f.id])
        return jsonify(f.dict())

    @app.post("/api/tools/<int:id>/assign-role")
    def assign_tool(id):
        d = request.get_json(silent=True) or {}
        role = d.get("role_name")
        tool = Tool.query.get_or_404(id)
        roles = set(loads(tool.assigned_roles))
        roles.add(role)
        tool.assigned_roles = dumps(sorted(roles))
        db.session.add(ToolRolePermission(tool_id=id, role_name=role))
        db.session.commit()
        return jsonify(tool.dict())

    @app.post("/api/company/start")
    def start_company():
        ensure_runtime(app)
        log("company_started")
        return jsonify(status="running")

    @app.post("/api/company/stop")
    def stop_company():
        app.config["RUNNING"] = False
        log("company_stopped")
        return jsonify(status="stopped")

    @app.post("/api/company/tick")
    def tick():
        return jsonify(run_tick())

    @app.get("/api/company/status")
    def status():
        return jsonify(running=app.config.get("RUNNING", False), runnable_tasks=runnable_tasks(), employees=Employee.query.count(), active_tasks=Task.query.filter(Task.status != "done").count(), ollama_url=os.getenv("OLLAMA_URL", "http://127.0.0.1:11434"), model=os.getenv("OLLAMA_MODEL", "llama3.2:3b"))

    @app.get("/api/company/activity")
    def activity():
        return jsonify([a.dict() for a in ActivityLog.query.order_by(ActivityLog.id.desc()).limit(100).all()])


app = app_factory()

if __name__ == "__main__":
    app.run(debug=True)
