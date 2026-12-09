import json, os
from dotenv import load_dotenv
from fastapi import FastAPI, UploadFile, File, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from openai import OpenAI

from tools import TOOLS, run_tool, get_time

load_dotenv()
app = FastAPI( title="Alfred", description="A friendly assistant who helps with daily tasks, schedules, small businesses and coding.", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"],
                   allow_methods=["*"], allow_headers=["*"])
oa = OpenAI(base_url="https://api.groq.com/openai/v1",
            api_key=os.getenv("GROQ_API_KEY") or "missing")

CHAT_MODEL = os.getenv("GROQ_CHAT_MODEL", "openai/gpt-oss-120b")
STT_MODEL = os.getenv("GROQ_STT_MODEL", "whisper-large-v3-turbo")

EMOTIONS = "happy, excited, love, sad, surprised, confused, wink, sleepy, determined, idle"


def check(token):
    if token != os.getenv("APP_TOKEN"):
        raise HTTPException(401, "Bad token")


def system_message():
    return {"role": "system", "content": f"""You are Alfred, a friendly assistant who helps with daily tasks, schedules,
small businesses and coding. Keep replies short and speakable.

You have tools for: time, math, tasks, notes, persistent memory, a small-business ledger
(clients, invoices, expenses, summary), files (list/search/mkdir/move/copy/rename inside the
allowed folder), web search, and weather. When the user asks you to add/list/complete tasks or
notes, remember something, do math, search the web, check the weather, manage the business
ledger, or list/move/copy/rename files, call the matching tool immediately instead of asking
questions. The current date and time is {get_time()}."""}


FORMAT_SYSTEM = f"""You wrap an assistant's reply into JSON for a talking desktop character.
Return ONLY JSON: {{"text": "<the reply, verbatim>", "emotion": "<one of: {EMOTIONS}>"}}.
Do not add, answer, or change anything; just wrap the given reply and pick a fitting emotion."""


class Chat(BaseModel):
    messages: list


def clean(text):
    return (text or "").replace("\u202f", " ").replace("\u00a0", " ").strip()


def parse_reply(text):
    text = clean(text)
    try:
        return json.loads(text[text.find("{"): text.rfind("}") + 1])
    except Exception:
        return {"text": text, "emotion": "idle"}


def finalize(answer):
    answer = clean(answer)
    if not answer:
        return {"text": "Sorry, I have nothing to add.", "emotion": "confused"}
    try:
        obj = json.loads(answer)
        if isinstance(obj, dict) and "text" in obj:
            obj["text"] = clean(obj["text"])
            obj.setdefault("emotion", "idle")
            return obj
    except Exception:
        pass
    try:
        r = oa.chat.completions.create(model=CHAT_MODEL, max_tokens=300,
                                       response_format={"type": "json_object"},
                                       messages=[{"role": "system", "content": FORMAT_SYSTEM},
                                                 {"role": "system", "content": "Assistant reply to wrap:\n" + answer}])
        obj = parse_reply(r.choices[0].message.content)
        obj["text"] = clean(obj.get("text", "")) or answer
        return obj
    except Exception:
        return {"text": answer, "emotion": "idle"}


def assistant_reply(history):
    messages = [system_message(), *history[-12:]]
    answer = ""
    for _ in range(6):
        r = oa.chat.completions.create(model=CHAT_MODEL, max_tokens=1024,
                                       tools=TOOLS, tool_choice="auto", messages=messages)
        msg = r.choices[0].message
        if not msg.tool_calls:
            answer = msg.content or ""
            break
        messages.append({
            "role": "assistant",
            "content": msg.content,
            "tool_calls": [{"id": tc.id, "type": "function",
                            "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                           for tc in msg.tool_calls],
        })
        for tc in msg.tool_calls:
            try:
                args = json.loads(tc.function.arguments or "{}")
            except Exception:
                args = {}
            messages.append({"role": "tool", "tool_call_id": tc.id,
                             "content": str(run_tool(tc.function.name, args))})
    else:
        answer = "Sorry, I got stuck on that one."
    return finalize(answer)


@app.post("/chat")
def chat(body: Chat, x_token: str = Header(None)):
    check(x_token)
    return assistant_reply(body.messages)


@app.post("/transcribe")
async def transcribe(file: UploadFile = File(...), x_token: str = Header(None)):
    check(x_token)
    data = await file.read()
    r = oa.audio.transcriptions.create(
        model=STT_MODEL, file=(file.filename or "audio.webm", data, file.content_type))
    return {"text": r.text}


@app.get("/")
def health():
    return {"ok": True}
