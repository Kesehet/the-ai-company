const pages = {
  "/": "chat",
  "/chat": "chat",
  "/dashboard": "dashboard",
  "/org": "org",
  "/tasks": "tasks",
  "/mail": "mail",
  "/drive": "drive",
  "/tools": "tools",
  "/activity": "activity",
};

const pageMeta = {
  chat: ["CEO Chat", "Talk To The CEO", "Start with a customer request. The CEO will ask for clarification if the brief is too vague, or start the company when the brief is ready."],
  dashboard: ["Dashboard", "Company Overview", "A plain-English view of what is happening right now while the company runs work automatically."],
  org: ["Org Chart", "Company Structure", "Departments, reporting lines, and what each employee is allowed to do inside the company."],
  tasks: ["Task Board", "Work Pipeline", "Tasks move by themselves as the runtime assigns work, employees submit output, and QA accepts or rejects it."],
  mail: ["Mail", "Internal Communication", "Mail is not just chat. Some mail types automatically update task status and move work to the next employee."],
  drive: ["Drive", "Company Files", "Employees store deliverables and plans here, then reference file IDs in mail instead of passing raw files."],
  tools: ["Tools", "Tool Registry", "Roles only receive tools assigned to them. Tool Developer owns new internal capabilities."],
  activity: ["Activity", "Live Activity Feed", "A chronological log of runtime actions, file uploads, mail, ticks, and project events."],
};

let state = {};
let selectedProjectId = localStorage.getItem("selectedProjectId") || "";
let intakeConversationId = localStorage.getItem("intakeConversationId") || crypto.randomUUID();
localStorage.setItem("intakeConversationId", intakeConversationId);

const api = path => fetch(path).then(r => r.json());
const byId = rows => Object.fromEntries(rows.map(row => [row.id, row]));
const text = value => value === null || value === undefined || value === "" ? "None" : value;
const employee = id => state.employeeMap[id]?.name || (id ? `Employee ${id}` : "Unassigned");
const project = id => state.projectMap[id]?.title || (id ? `Project ${id}` : "No project");
const fileRef = id => id ? `F${id}` : "No file";
const statusClass = value => `status ${String(value || "").replaceAll("_", "-")}`;
const linkify = value => String(value || "").replace(/(\/api\/projects\/\d+\/(?:deliverable\/download|deliverables\.zip))/g, `<a href="$1">$1</a>`);

function currentPage() {
  return pages[location.pathname] || "dashboard";
}

function setPage() {
  const page = currentPage();
  const meta = pageMeta[page];
  document.querySelectorAll(".page").forEach(el => el.classList.remove("active"));
  document.getElementById(`${page}Page`).classList.add("active");
  document.querySelectorAll("nav a").forEach(a => a.classList.toggle("active", a.dataset.page === page));
  pageEyebrow.textContent = meta[0];
  pageTitle.textContent = meta[1];
  pageCopy.textContent = meta[2];
}

function metric(label, value, help) {
  return `<div class="metric"><span>${label}</span><strong>${value}</strong><small>${help}</small></div>`;
}

function panel(title, body, cls = "") {
  return `<div class="panel ${cls}"><div class="panel-head"><h3>${title}</h3></div>${body}</div>`;
}

function empty(message) {
  return `<div class="empty">${message}</div>`;
}

function taskCard(task) {
  return `<article class="task-card">
    <div class="task-top"><b>${task.title}</b><span class="${statusClass(task.status)}">${task.status}</span></div>
    <p>${task.description}</p>
    <dl>
      <dt>Owner</dt><dd>${employee(task.assigned_to)}</dd>
      <dt>Project</dt><dd>${project(task.project_id)}</dd>
      <dt>Priority</dt><dd>${task.priority}</dd>
      <dt>Type</dt><dd>${task.task_type}</dd>
    </dl>
    ${task.result_summary ? `<div class="note">${task.result_summary}</div>` : ""}
  </article>`;
}

function mailCard(mail) {
  return `<article class="mail-card">
    <div class="task-top"><b>${mail.subject}</b><span class="${statusClass(mail.mail_type)}">${mail.mail_type}</span></div>
    <p>${mail.body}</p>
    <dl>
      <dt>From</dt><dd>${employee(mail.from_employee_id)}</dd>
      <dt>To</dt><dd>${employee(mail.to_employee_id)}</dd>
      <dt>Task</dt><dd>${mail.related_task_id ? `T${mail.related_task_id}` : "None"}</dd>
      <dt>Files</dt><dd>${mail.attachments?.length ? mail.attachments.map(fileRef).join(", ") : "None"}</dd>
    </dl>
  </article>`;
}

function fileCard(file) {
  return `<article class="file-card">
    <div class="task-top"><b>${fileRef(file.id)} ${file.name}</b><span class="${statusClass(file.status)}">${file.status}</span></div>
    <dl>
      <dt>Project</dt><dd>${project(file.project_id)}</dd>
      <dt>Task</dt><dd>${file.task_id ? `T${file.task_id}` : "None"}</dd>
      <dt>Uploaded by</dt><dd>${employee(file.uploaded_by_employee_id)}</dd>
      <dt>Version</dt><dd>${file.version}</dd>
      <dt>Size</dt><dd>${file.size} bytes</dd>
    </dl>
    <a class="link-button" href="/api/files/${file.id}/download">Download</a>
  </article>`;
}

function renderDashboard() {
  const activeTasks = state.tasks.filter(t => t.status !== "done");
  const blocked = state.tasks.filter(t => ["blocked", "escalated", "qa_failed"].includes(t.status));
  const done = state.tasks.filter(t => t.status === "done");
  const recentMail = state.mail.slice(0, 4).map(mailCard).join("") || empty("No internal mail yet.");
  const recentActivity = state.activity.slice(0, 6).map(a => `<li><b>${a.action}</b><span>${a.detail || "No detail"}</span><small>${a.created_at}</small></li>`).join("");
  dashboardPage.innerHTML = `
    <div class="metrics">
      ${metric("Employees", state.employees.length, "Active company staff")}
      ${metric("Runtime", state.status.running ? "Running" : "Idle", `${state.status.runnable_tasks} runnable task(s)`)}
      ${metric("Active tasks", activeTasks.length, "Work not done yet")}
      ${metric("Blocked / failed", blocked.length, "Needs attention")}
      ${metric("Completed", done.length, "QA passed or done")}
    </div>
    <div class="two-col">
      ${panel("What happens automatically", `<ol class="explain">
        <li>Creating a project starts the company runtime.</li>
        <li>The runtime finds the next assigned or QA-pending task.</li>
        <li>The assigned employee performs their part of the workflow.</li>
        <li>Mail is sent to the next employee and may update task status.</li>
        <li>Drive files and activity logs are created as evidence.</li>
        <li>When no runnable tasks remain, the runtime stops itself.</li>
      </ol>`)}
      ${panel("Current work", activeTasks.map(taskCard).join("") || empty("No active tasks. Create a project to start the office."))}
    </div>
    <div class="two-col">
      ${panel("Latest project brief", briefView(state.briefs[0]))}
      ${panel("Quality gates", gateView(state.gates.slice(0, 6)))}
    </div>
    <div class="two-col">
      ${panel("Project staffing", staffingView(state.staffing.slice(0, 10)))}
      ${panel("How teams expand", `<ol class="explain">
        <li>HR reads the approved brief and picks the roles this project needs.</li>
        <li>Missing specialists are hired from role templates.</li>
        <li>Idle roles that are not suitable are released from that project.</li>
        <li>If a missing internal capability is needed, Tool Developer builds it before delivery starts.</li>
      </ol>`)}
    </div>
    <div class="two-col">
      ${panel("Recent mail", recentMail)}
      ${panel("Recent activity", `<ul class="timeline compact">${recentActivity}</ul>`)}
    </div>`;
}

function briefView(brief) {
  if (!brief) return empty("No approved brief yet. Use CEO Chat to start intake.");
  return `<article class="brief-card">
    <div class="score"><span>Requirement score</span><strong>${brief.requirement_score}</strong></div>
    <dl>
      <dt>Goal</dt><dd>${text(brief.business_goal)}</dd>
      <dt>Audience</dt><dd>${text(brief.target_audience)}</dd>
      <dt>Deliverables</dt><dd>${brief.deliverables.join(", ") || "None"}</dd>
      <dt>Style</dt><dd>${text(brief.style_direction)}</dd>
      <dt>Open questions</dt><dd>${brief.open_questions.length ? brief.open_questions.join("; ") : "None"}</dd>
      <dt>Criteria</dt><dd>${brief.acceptance_criteria.join("; ")}</dd>
    </dl>
  </article>`;
}

function gateView(gates) {
  if (!gates.length) return empty("No quality gates yet.");
  return `<div class="gate-list">${gates.map(g => `<article><b>${g.stage}</b><span class="${statusClass(g.status)}">${g.status}</span><p>${g.notes || "Waiting"}</p></article>`).join("")}</div>`;
}

function staffingView(rows) {
  if (!rows.length) return empty("No project staffing decisions yet.");
  return `<div class="staffing-list">${rows.map(row => `<article>
    <div><b>${employee(row.employee_id)}</b><span>${row.role_name}</span></div>
    <span class="${statusClass(row.action)}">${row.action}</span>
    <p>${row.reason}</p>
  </article>`).join("")}</div>`;
}

function renderChat() {
  const projectOptions = [`<option value="">New project intake</option>`].concat(state.projects.map(p => `<option value="${p.id}" ${String(p.id) === String(selectedProjectId) ? "selected" : ""}>Project ${p.id}: ${p.title}</option>`)).join("");
  const messages = state.chat.map(m => `<div class="chat-message ${m.speaker.toLowerCase()}"><b>${m.speaker}</b><p>${linkify(m.body)}</p></div>`).join("") || empty("Send a request to the CEO to begin a new project.");
  chatPage.innerHTML = `<div class="chat-layout">
    <div>
      <div class="chat-controls">
        <label><span>Conversation</span><select id="projectSelect">${projectOptions}</select></label>
        <button id="newProjectBtn" type="button">Start New Project</button>
      </div>
      <div class="chat-window">${messages}</div>
    </div>
    <form id="chatForm" class="chat-form">
      <label><span>Message to CEO</span><textarea name="message" placeholder="Describe what you need, the output file or format, required sections, constraints, and success criteria."></textarea></label>
      <button>Send to CEO</button>
    </form>
  </div>`;
  chatForm.addEventListener("submit", async event => {
    event.preventDefault();
    const button = chatForm.querySelector("button");
    button.disabled = true;
    button.textContent = "Sending...";
    const payload = Object.fromEntries(new FormData(chatForm));
    payload.conversation_id = intakeConversationId;
    if (selectedProjectId) payload.project_id = Number(selectedProjectId);
    const response = await fetch("/api/chat", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    const result = await response.json();
    if (result.project?.id) {
      selectedProjectId = String(result.project.id);
      localStorage.setItem("selectedProjectId", selectedProjectId);
    }
    button.disabled = false;
    button.textContent = "Send to CEO";
    await refresh();
  });
  projectSelect.addEventListener("change", async event => {
    selectedProjectId = event.target.value;
    selectedProjectId ? localStorage.setItem("selectedProjectId", selectedProjectId) : localStorage.removeItem("selectedProjectId");
    await refresh();
  });
  newProjectBtn.addEventListener("click", async () => {
    selectedProjectId = "";
    intakeConversationId = crypto.randomUUID();
    localStorage.setItem("intakeConversationId", intakeConversationId);
    localStorage.removeItem("selectedProjectId");
    await refresh();
  });
}

function renderOrg() {
  const root = state.employees.find(e => !e.manager_id);
  const children = id => state.employees.filter(e => e.manager_id === id);
  const node = emp => `<li><article class="person">
      <b>${emp.name}</b><span>${emp.role}</span><small>${emp.department}</small>
      <p>${emp.specialties?.join(", ") || emp.allowed_tools.join(", ")}</p>
      <p>Status: ${emp.status}${emp.current_task_id ? `, working on T${emp.current_task_id}` : ""}</p>
    </article>${children(emp.id).length ? `<ul>${children(emp.id).map(node).join("")}</ul>` : ""}</li>`;
  orgPage.innerHTML = `<div class="two-col wide-left">
    ${panel("Reporting structure", `<ul class="org-tree">${root ? node(root) : ""}</ul>`)}
    ${panel("Role rules", state.roles.map(r => `<article class="role-row"><b>${r.role_name}</b><span>Reports to ${r.reporting_to || "board"}</span><p>${r.allowed_tools.join(", ")}</p></article>`).join(""))}
  </div>`;
}

function renderTasks() {
  tasksPage.innerHTML = `<div class="board">${TASK_STATUSES.map(status => {
    const tasks = state.tasks.filter(t => t.status === status);
    return `<div class="lane"><h3>${status.replaceAll("_", " ")} <span>${tasks.length}</span></h3>${tasks.map(taskCard).join("") || empty("No tasks")}</div>`;
  }).join("")}</div>`;
}

function renderMail() {
  mailPage.innerHTML = `<div class="two-col wide-left">
    ${panel("Internal mail", state.mail.map(mailCard).join("") || empty("No mail yet."))}
    ${panel("Automatic mail effects", `<dl class="rules">
      <dt>TASK_READY_FOR_QA</dt><dd>Moves the task to qa_pending.</dd>
      <dt>QA_FAILED</dt><dd>Moves the task to qa_failed and returns it to Developer.</dd>
      <dt>QA_PASSED</dt><dd>Moves the task to done.</dd>
      <dt>BLOCKED</dt><dd>Marks the task blocked.</dd>
      <dt>ESCALATION</dt><dd>Marks the task escalated and alerts CEO.</dd>
    </dl>`)}
  </div>`;
}

function renderDrive() {
  drivePage.innerHTML = `<div class="two-col wide-left">
    ${panel("Drive files", state.files.map(fileCard).join("") || empty("No files uploaded yet."))}
    ${panel("How Drive is used", `<p class="body-copy">Employees upload plans, deliverables, reports, and tool outputs. Mail should reference file IDs like F3, so the company has one versioned source of truth.</p>`)}
  </div>`;
}

function renderTools() {
  toolsPage.innerHTML = `<div class="tool-grid">${state.tools.map(tool => `<article class="tool-card">
    <div class="task-top"><b>${tool.name}</b><span class="${statusClass(tool.status)}">${tool.status}</span></div>
    <p>${tool.description}</p>
    <div class="schema-grid">
      <div>${schemaView("Inputs", tool.input_schema)}</div>
      <div>${schemaView("Outputs", tool.output_schema)}</div>
    </div>
    <small>Available to</small>
    <div class="chips">${tool.assigned_roles.map(r => `<span>${r}</span>`).join("")}</div>
  </article>`).join("")}</div>`;
}

function schemaView(title, schema) {
  const entries = Object.entries(schema || {});
  if (!entries.length) return `<h4>${title}</h4><p class="schema-empty">No schema registered.</p>`;
  return `<h4>${title}</h4><dl class="schema-list">${entries.map(([key, value]) => `<dt>${key}</dt><dd>${Array.isArray(value) ? value.join(", ") : value}</dd>`).join("")}</dl>`;
}

function renderActivity() {
  activityPage.innerHTML = panel("Runtime log", `<ul class="timeline">${state.activity.map(a => `<li><b>${a.action}</b><span>${a.detail || "No detail"}</span><small>${employee(a.actor_id)} - ${a.created_at}</small></li>`).join("") || empty("No activity yet.")}</ul>`);
}

function renderAll() {
  runtimeModel.textContent = state.status.running ? "Running" : "Idle";
  runtimeUrl.textContent = `${state.status.model} at ${state.status.ollama_url}`;
  renderChat();
  renderDashboard();
  renderOrg();
  renderTasks();
  renderMail();
  renderDrive();
  renderTools();
  renderActivity();
  setPage();
}

async function refresh() {
  const chatPath = selectedProjectId ? `/api/chat?project_id=${selectedProjectId}` : `/api/chat?conversation_id=${encodeURIComponent(intakeConversationId)}`;
  const staffingPath = selectedProjectId ? `/api/staffing?project_id=${selectedProjectId}` : "/api/staffing";
  const [status, employees, roles, projects, tasks, mail, files, tools, activity, briefs, gates, chat, staffing] = await Promise.all([
    api("/api/company/status"),
    api("/api/employees"),
    api("/api/roles"),
    api("/api/projects"),
    api("/api/tasks"),
    api("/api/mail"),
    api("/api/files"),
    api("/api/tools"),
    api("/api/company/activity"),
    api("/api/briefs"),
    api("/api/gates"),
    api(chatPath),
    api(staffingPath),
  ]);
  state = { status, employees, roles, projects, tasks, mail, files, tools, activity, briefs, gates, chat, staffing, employeeMap: byId(employees), projectMap: byId(projects) };
  renderAll();
}

startBtn.addEventListener("click", async () => {
  startBtn.disabled = true;
  startBtn.textContent = "Starting...";
  await fetch("/api/company/start", { method: "POST" });
  startBtn.disabled = false;
  startBtn.textContent = "Start Runtime";
  await refresh();
});

stopBtn.addEventListener("click", async () => {
  stopBtn.disabled = true;
  await fetch("/api/company/stop", { method: "POST" });
  stopBtn.disabled = false;
  await refresh();
});

refreshBtn.addEventListener("click", refresh);
window.addEventListener("popstate", setPage);
refresh();
setInterval(refresh, 5000);
