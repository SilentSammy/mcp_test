# WhatsApp Bot Framework

AI-powered WhatsApp bot with MCP integration and OpenAI Agents SDK. Reusable infrastructure (`wapp/`) + domain-specific business logic in the same project.

## Structure

```
court_access/                   # This project = user database domain
├── wapp/                       # Reusable bot infrastructure
│   ├── wapp_agent.py           # WhatsApp API client
│   ├── convo.py                # Multi-user conversation manager
│   └── wapp_bot.py             # Generic MCP + OpenAI bot runtime
│
├── data/                       # Domain data
│   ├── users.csv               # User database
│   └── photos/                 # User profile images
│
├── ai_convo.py                 # AI bot (pure natural language)
├── guided_convo.py             # Guided bot (pure menu-driven)
├── hybrid_convo.py             # Hybrid bot (menu + AI escalation)
├── api.py                      # Domain API with MCP wrapper
├── wapp.json                   # WhatsApp API credentials
├── .env                        # OPENAI_API_KEY=sk-proj-...
└── requirements.txt            # Dependencies
```

**Philosophy:** Each project directory is dedicated to ONE domain. To build a different bot (e.g., court scheduling), create a new project folder and copy `wapp/` over.

## Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure Credentials

**`.env`** (create if missing):
```
OPENAI_API_KEY=sk-proj-your-key-here
```

**`wapp.json`** (already configured):
```json
{
  "url": "https://graph.facebook.com/v22.0",
  "token": "your-whatsapp-token",
  "challenge": "12345678",
  "phone": "your-phone-number-id"
}
```

### 3. Run the Bot

**Terminal 1 - Start API/MCP server:**
```bash
python api.py
```
Server runs on http://localhost:8000 with MCP endpoint at `/mcp`

**Terminal 2 - Choose your bot mode:**

**Option A: Hybrid Mode (recommended - menu with AI escalation)**
```bash
python hybrid_convo.py
```
Starts with guided menu. Automatically escalates to AI when input doesn't match menu options. Best of both worlds!

**Option B: Pure AI Mode (natural language only)**
```bash
python ai_convo.py
```
Full conversational AI. Type anything in natural language, no menus.

**Option C: Pure Guided Mode (menus only, no AI)**
```bash
python guided_convo.py
```
Traditional step-by-step menus. No AI costs, works offline.

### 4. Chat with the Bot

**Hybrid Mode** (recommended):
- Menu appears with options like "List all users 📋", "Create new user ➕"
- Tap menu items for guided flows
- OR type natural language: "show me gmail users", "create a user named..."
- AI activates automatically when input doesn't match menu format
- Say "show me the menu" to return to guided mode

**Pure AI Mode**:
- "Show me all users"
- "Create a user named Sarah, email sarah@test.com, age 28"
- "Update user 2's email to new@example.com"
- "Delete user 3" (admin only)

**Pure Guided Mode**:
- Select from menus only
- Follow step-by-step button prompts
- No natural language support

## Features

✅ **Three modes** - Pure AI, Pure Guided, or Hybrid (menu + AI escalation)  
✅ **Intelligent escalation** - Hybrid mode detects unparseable input and switches to AI  
✅ **Graceful fallback** - AI errors automatically return to guided menu  
✅ **Auto-discovery** - MCP tools discovered from OpenAPI spec  
✅ **WhatsApp UI** - Interactive buttons and list menus  
✅ **Access control** - Admin vs non-admin permissions (both menu and AI)  
✅ **Unified history** - AI receives context from menu selections  
✅ **Media support** - Send photos from filesystem  
✅ **Multi-user** - Separate conversations per WhatsApp user  

## Creating a New Domain Bot

For a different domain (e.g., sports court scheduling), create a new project:

### 1. Create New Project Folder
```bash
cd ..
mkdir court_scheduling
cd court_scheduling
```

### 2. Copy Infrastructure
```bash
# Copy the reusable wapp/ folder
cp -r ../court_access/wapp .
cp ../court_access/wapp.json .
cp ../court_access/.env .
cp ../court_access/requirements.txt .
```

### 3. Create Domain API (`api.py`)
```python
from fastapi import FastAPI
from fastapi_mcp import FastApiMCP

fastapi_app = FastAPI()

@fastapi_app.get("/courts")
def get_courts():
    return [{"id": 1, "name": "Tennis Court A", "status": "available"}]

@fastapi_app.post("/bookings")
def create_booking(court_id: int, user: str, time: str):
    return {"status": "booked", "court_id": court_id, "time": time}

# Wrap with MCP
app = FastApiMCP(fastapi_app)
app.mount_http()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(fastapi_app, host="0.0.0.0", port=8000)
```

### 4. Create Bot Config (`ai_convo.py`)
```python
from wapp.wapp_bot import BotConfig, run_bot

config = BotConfig(
    system_prompt=(
        "You help users book sports courts. "
        "Use send_buttons for confirmations. "
        "Be friendly and concise."
    ),
    mcp_server_url="http://localhost:8000/mcp",
    model="gpt-4o",
    agent_name="Courts Assistant",
)

if __name__ == "__main__":
    run_bot(config)
```

### 5. Run It
```bash
python api.py       # Terminal 1
python ai_convo.py  # Terminal 2
```

That's it! The `wapp/` infrastructure is reusable across all your bot projects.

## Customizing Your Bot

### Access Control

Edit `ai_convo.py` to define who can use which tools:

```python
ADMIN_IDS = {"50766180742"}  # Full access
NON_ADMIN_TOOLS = {"get_courts", "view_schedule"}  # Public tools

def tool_filter(ctx, tool) -> bool:
    convo = ctx.run_context.context
    if convo.user_id in ADMIN_IDS:
        return True
    return tool.name in NON_ADMIN_TOOLS

config = BotConfig(..., tool_filter=tool_filter)
```

### Custom Function Tools

Add domain-specific tools beyond MCP:

```python
from agents import function_tool, RunContextWrapper
from wapp.convo import Convo
from wapp.wapp_agent import build_media

@function_tool
async def send_schedule_image(ctx: RunContextWrapper[Convo], date: str) -> str:
    """Generate and send a visual schedule for the given date."""
    image_path = f"data/schedules/{date}.png"
    # Generate your image here...
    media_id = await ctx.context.agent.upload_media(image_path)
    await ctx.context.send_message(build_media(media_id))
    return f"Schedule for {date} sent"

config = BotConfig(..., extra_tools=[send_schedule_image])
```

### Media Directory

Enable the built-in `send_photo` tool:

```python
import os

config = BotConfig(
    ...,
    media_dir=os.path.join(os.path.dirname(__file__), "data", "images"),
)
```

Now the LLM can call `send_photo("filename.jpg")` to send images from `data/images/`.

## Troubleshooting

**Bot not responding:**
- Check API server is running (`http://localhost:8000`)
- Verify `OPENAI_API_KEY` in `.env`
- Check terminal for errors

**MCP tools not discovered:**
- Ensure FastAPI app is created before `FastApiMCP()` wrapper
- Verify MCP endpoint: `curl -X POST http://localhost:8000/mcp -H "Content-Type: application/json" -d '{"jsonrpc":"2.0","method":"tools/list","id":1}'`

**Access control not working:**
- Verify `cache_tools_list=False` in `MCPServerStreamableHttp` (already set in `wapp/wapp_bot.py`)
- Check `tool_filter` function is passed to `BotConfig`

**Import errors:**
- Run scripts from project root: `python api.py` and `python ai_convo.py`
- Don't run from subdirectories
