import ast, fnmatch, html as html_lib, json, math, os, re, shutil, urllib.parse, urllib.request
from datetime import datetime
from pathlib import Path

import store


def _now():
    return datetime.now().strftime("%A %d %B %Y, %H:%M")


# ---------------- time / math ----------------
_ALLOWED = {k: getattr(math, k) for k in dir(math) if not k.startswith("_")}
_ALLOWED.update({"abs": abs, "round": round, "min": min, "max": max, "sum": sum, "pow": pow})


def _eval(node):
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp):
        a, b = _eval(node.left), _eval(node.right)
        ops = {ast.Add: lambda x, y: x + y, ast.Sub: lambda x, y: x - y,
               ast.Mult: lambda x, y: x * y, ast.Div: lambda x, y: x / y,
               ast.FloorDiv: lambda x, y: x // y, ast.Mod: lambda x, y: x % y,
               ast.Pow: lambda x, y: x ** y}
        return ops[type(node.op)](a, b)
    if isinstance(node, ast.UnaryOp):
        v = _eval(node.operand)
        return +v if isinstance(node.op, ast.UAdd) else -v
    if isinstance(node, ast.Name) and node.id in _ALLOWED:
        return _ALLOWED[node.id]
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _ALLOWED:
        return _ALLOWED[node.func.id](*[_eval(a) for a in node.args])
    raise ValueError("unsupported expression")


def get_time():
    return _now()


def calculate(expression):
    expr = str(expression).replace("^", "**").replace("×", "*").replace("÷", "/")
    return str(_eval(ast.parse(expr, mode="eval")))


# ---------------- tasks ----------------
def _task_id(tasks):
    return max([t["id"] for t in tasks], default=0) + 1


def add_task(text):
    text = text.strip()
    if not text:
        return "Nothing to add."
    state = {}

    def m(tasks):
        tid = _task_id(tasks)
        tasks.append({"id": tid, "text": text, "done": False, "created": _now()})
        state["id"] = tid
    store.update("tasks.json", [], m)
    return f"Added task #{state['id']}: {text}"


def list_tasks(include_done=False):
    tasks = store.read("tasks.json", [])
    items = [t for t in tasks if include_done or not t["done"]]
    if not items:
        return "No tasks."
    return "\n".join(f"#{t['id']} [{'x' if t['done'] else ' '}] {t['text']}" for t in items)


def complete_task(task_id):
    state = {}

    def m(tasks):
        for t in tasks:
            if t["id"] == int(task_id):
                t["done"] = True
                state["text"] = t["text"]
                break
    store.update("tasks.json", [], m)
    return (f"Completed task #{task_id}: {state['text']}" if "text" in state
            else f"No task #{task_id}.")


# ---------------- notes ----------------
def add_note(text):
    text = text.strip()
    if not text:
        return "Nothing to save."
    state = {}

    def m(notes):
        nid = max([n["id"] for n in notes], default=0) + 1
        notes.append({"id": nid, "text": text, "created": _now()})
        state["id"] = nid
    store.update("notes.json", [], m)
    return f"Saved note #{state['id']}."


def list_notes():
    notes = store.read("notes.json", [])
    if not notes:
        return "No notes."
    return "\n".join(f"#{n['id']} ({n['created']}) {n['text']}" for n in notes)


# ---------------- memory ----------------
def remember(key, value):
    key = key.strip()
    store.update("memory.json", {}, lambda mem: mem.__setitem__(key, str(value)))
    return f"Remembered {key} = {value}"


def recall(query=""):
    mem = store.read("memory.json", {})
    if not mem:
        return "I don't have anything in memory yet."
    q = (query or "").strip().lower()
    tokens = [t for t in re.split(r"[^a-z0-9]+", q) if t]
    if not tokens:
        items = dict(mem)
    else:
        items = {k: v for k, v in mem.items()
                 if all(t in f"{k} {v}".lower().replace("_", " ") for t in tokens)}
    if not items:
        return f"Nothing in memory matches '{query}'."
    return "\n".join(f"{k}: {v}" for k, v in items.items())


# ---------------- business ledger ----------------
def _business():
    return store.read("business.json", {"clients": [], "invoices": [], "expenses": [], "next_invoice": 1})


def business(action, name="", amount=0, description="", client="", id=None):
    action = (action or "").lower()
    state = {}

    def m(biz):
        biz.setdefault("clients", [])
        biz.setdefault("invoices", [])
        biz.setdefault("expenses", [])
        biz.setdefault("next_invoice", 1)
        if action == "add_client":
            biz["clients"].append({"id": len(biz["clients"]) + 1, "name": name, "created": _now()})
            state["msg"] = f"Added client: {name}"
        elif action == "list_clients":
            state["msg"] = ("Clients: " + ", ".join(c["name"] for c in biz["clients"])) if biz["clients"] else "No clients yet."
        elif action == "add_invoice":
            inv = {"id": biz["next_invoice"], "client": client, "amount": float(amount or 0),
                   "description": description, "paid": False, "created": _now()}
            biz["invoices"].append(inv)
            biz["next_invoice"] += 1
            state["msg"] = f"Invoice #{inv['id']} for {client}: {inv['amount']} - {description or 'no description'}"
        elif action == "list_invoices":
            if not biz["invoices"]:
                state["msg"] = "No invoices yet."
            else:
                state["msg"] = "\n".join(
                    f"#{i['id']} {i['client']} {i['amount']} [{'PAID' if i['paid'] else 'unpaid'}] {i['description']}"
                    for i in biz["invoices"])
        elif action == "mark_invoice_paid":
            for i in biz["invoices"]:
                if i["id"] == int(id or 0):
                    i["paid"] = True
                    state["msg"] = f"Marked invoice #{i['id']} as paid."
                    break
            state.setdefault("msg", f"No invoice #{id}.")
        elif action == "add_expense":
            biz["expenses"].append({"amount": float(amount or 0), "description": description, "created": _now()})
            state["msg"] = f"Added expense: {amount} - {description}"
        elif action == "summary":
            income = sum(i["amount"] for i in biz["invoices"] if i["paid"])
            unpaid = sum(i["amount"] for i in biz["invoices"] if not i["paid"])
            expenses = sum(e["amount"] for e in biz["expenses"])
            state["msg"] = (f"Paid income: {income:.2f} | Outstanding: {unpaid:.2f} | "
                            f"Expenses: {expenses:.2f} | Balance: {income - expenses:.2f}")
        else:
            state["msg"] = "Unknown business action."
    store.update("business.json", {"clients": [], "invoices": [], "expenses": [], "next_invoice": 1}, m)
    return state.get("msg", "Done.")


# ---------------- files ----------------
ROOT = Path(os.getenv("ALFRED_FILES_DIR") or Path.home()).resolve()


def _safe(p):
    target = Path(p)
    target = (target if target.is_absolute() else ROOT / target).resolve()
    if target != ROOT and ROOT not in target.parents:
        raise ValueError(f"That path is outside the allowed folder ({ROOT}).")
    return target


def files(action, path=".", dest="", new_name=""):
    action = (action or "").lower()
    if action == "list":
        d = _safe(path)
        if not d.is_dir():
            return f"Not a folder: {path}"
        rows = []
        for e in sorted(d.iterdir())[:100]:
            kind = "dir" if e.is_dir() else "file"
            size = "" if e.is_dir() else f" {e.stat().st_size} bytes"
            rows.append(f"[{kind}] {e.name}{size}")
        return f"{d}:\n" + ("\n".join(rows) if rows else "(empty)")
    if action == "search":
        base = _safe(".")
        pattern = path or "*"
        matches = []
        for dirpath, dirnames, filenames in os.walk(base, onerror=lambda e: None):
            for name in filenames + dirnames:
                if fnmatch.fnmatch(name, pattern):
                    matches.append(str(Path(dirpath) / name))
                    if len(matches) >= 50:
                        break
            if len(matches) >= 50:
                break
        return "\n".join(matches) if matches else "No matching files."
    if action == "mkdir":
        d = _safe(path)
        d.mkdir(parents=True, exist_ok=True)
        return f"Created folder: {d}"
    if action in ("move", "copy"):
        src = _safe(path)
        if not src.exists():
            return f"Not found: {path}"
        dst = _safe(dest)
        if dst.is_dir():
            dst = dst / src.name
        if dst.exists():
            return f"Refusing to overwrite existing: {dst}"
        (shutil.move if action == "move" else shutil.copy2)(str(src), str(dst))
        return f"{'Moved' if action == 'move' else 'Copied'} {src} -> {dst}"
    if action == "rename":
        src = _safe(path)
        if not src.exists():
            return f"Not found: {path}"
        dst = src.with_name(new_name)
        if dst.exists():
            return f"Refusing to overwrite existing: {dst}"
        src.rename(dst)
        return f"Renamed {src.name} -> {dst.name}"
    return "Unknown file action."


# ---------------- web / weather ----------------
def web_search(query, max_results=5):
    url = "https://html.duckduckgo.com/html/?q=" + urllib.parse.quote(query)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    page = urllib.request.urlopen(req, timeout=15).read().decode("utf-8", "ignore")
    out = []
    for m in re.finditer(r"<a\b[^>]*result__a[^>]*>.*?</a>", page, re.S):
        block = m.group(0)
        href = re.search(r'href="([^"]+)"', block)
        title = html_lib.unescape(re.sub("<[^>]+>", "", block)).strip()
        if not href:
            continue
        link = html_lib.unescape(href.group(1))
        if link.startswith("//duckduckgo.com/l/"):
            q = urllib.parse.parse_qs(urllib.parse.urlparse("https:" + link).query)
            link = q.get("uddg", [link])[0]
        if title:
            out.append(f"{len(out) + 1}. {title}\n   {link}")
        if len(out) >= int(max_results):
            break
    return "\n".join(out) if out else "No results (search may be rate-limited right now)."


def get_weather(location=""):
    loc = urllib.parse.quote((location or "").strip())
    url = f"https://wttr.in/{loc}?format=j1"
    req = urllib.request.Request(url, headers={"User-Agent": "Alfred/0.1"})
    data = json.loads(urllib.request.urlopen(req, timeout=15).read().decode("utf-8"))
    cur = data["current_condition"][0]
    area = (data.get("nearest_area") or [{}])[0]
    place = ", ".join(x["value"] for x in area.get("areaName", [])) or (location or "your location")
    desc = cur["weatherDesc"][0]["value"]
    return (f"{place}: {desc}, {cur['temp_C']}°C (feels {cur['FeelsLikeC']}°C), "
            f"humidity {cur['humidity']}%, wind {cur['windspeedKmph']} km/h")


# ---------------- dispatch ----------------
def run_tool(name, args):
    args = args or {}
    try:
        if name == "get_time":
            return get_time()
        if name == "calculate":
            return calculate(args.get("expression", ""))
        if name == "add_task":
            return add_task(args.get("text", ""))
        if name == "list_tasks":
            return list_tasks(bool(args.get("include_done", False)))
        if name == "complete_task":
            return complete_task(args.get("task_id"))
        if name == "add_note":
            return add_note(args.get("text", ""))
        if name == "list_notes":
            return list_notes()
        if name == "remember":
            return remember(args.get("key", ""), args.get("value", ""))
        if name == "recall":
            return recall(args.get("query", ""))
        if name == "business":
            return business(args.get("action", ""), name=args.get("name", ""),
                            amount=args.get("amount", 0), description=args.get("description", ""),
                            client=args.get("client", ""), id=args.get("id"))
        if name == "files":
            return files(args.get("action", ""), path=args.get("path", "."),
                         dest=args.get("dest", ""), new_name=args.get("new_name", ""))
        if name == "web_search":
            return web_search(args.get("query", ""), args.get("max_results", 5))
        if name == "get_weather":
            return get_weather(args.get("location", ""))
        return f"Unknown tool: {name}"
    except Exception as e:
        return f"Tool error: {e}"


TOOLS = [
    {"type": "function", "function": {"name": "get_time",
     "description": "Get the current date and time.", "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "calculate",
     "description": "Evaluate a math expression, e.g. '(2+3)*4' or 'sqrt(16)'.",
     "parameters": {"type": "object", "properties": {"expression": {"type": "string"}}, "required": ["expression"]}}},
    {"type": "function", "function": {"name": "add_task",
     "description": "Add a to-do task.", "parameters": {"type": "object",
     "properties": {"text": {"type": "string"}}, "required": ["text"]}}},
    {"type": "function", "function": {"name": "list_tasks",
     "description": "List tasks (by default only unfinished ones).", "parameters": {"type": "object",
     "properties": {"include_done": {"type": "boolean"}}}}},
    {"type": "function", "function": {"name": "complete_task",
     "description": "Mark a task done by its number.", "parameters": {"type": "object",
     "properties": {"task_id": {"type": "integer"}}, "required": ["task_id"]}}},
    {"type": "function", "function": {"name": "add_note",
     "description": "Save a note.", "parameters": {"type": "object",
     "properties": {"text": {"type": "string"}}, "required": ["text"]}}},
    {"type": "function", "function": {"name": "list_notes",
     "description": "List saved notes.", "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "remember",
     "description": "Store a persistent fact or preference about the user.",
     "parameters": {"type": "object", "properties": {"key": {"type": "string"}, "value": {"type": "string"}},
     "required": ["key", "value"]}}},
    {"type": "function", "function": {"name": "recall",
     "description": "Look up stored facts; leave query empty to list everything.",
     "parameters": {"type": "object", "properties": {"query": {"type": "string"}}}}},
    {"type": "function", "function": {"name": "business",
     "description": "Manage a small-business ledger: clients, invoices, expenses, summary.",
     "parameters": {"type": "object", "properties": {
        "action": {"type": "string", "enum": ["add_client", "list_clients", "add_invoice",
                   "list_invoices", "mark_invoice_paid", "add_expense", "summary"]},
        "name": {"type": "string"}, "amount": {"type": "number"},
        "description": {"type": "string"}, "client": {"type": "string"}, "id": {"type": "integer"}},
        "required": ["action"]}}},
    {"type": "function", "function": {"name": "files",
     "description": "Manage files inside the allowed folder: list, search, mkdir, move, copy, rename.",
     "parameters": {"type": "object", "properties": {
        "action": {"type": "string", "enum": ["list", "search", "mkdir", "move", "copy", "rename"]},
        "path": {"type": "string"}, "dest": {"type": "string"}, "new_name": {"type": "string"}},
        "required": ["action"]}}},
    {"type": "function", "function": {"name": "web_search",
     "description": "Search the web with DuckDuckGo and return top results.",
     "parameters": {"type": "object", "properties": {
        "query": {"type": "string"}, "max_results": {"type": "integer"}}, "required": ["query"]}}},
    {"type": "function", "function": {"name": "get_weather",
     "description": "Get current weather for a city (empty for current location).",
     "parameters": {"type": "object", "properties": {"location": {"type": "string"}}}}},
]
