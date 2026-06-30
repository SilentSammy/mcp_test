"""
Domain configuration for the WhatsApp bot.

All reusable plumbing (agent loop, WhatsApp UI tools) lives in wapp/.
This file only declares what is specific to *this* deployment:
the system prompt, database client, access-control rules, and media dir.
"""
import os
from datetime import datetime

from bot.client import ToolEnabledHttpClient, wrap_tool
from server import fastapi_app, get_users, get_user, create_user, update_user, delete_user

from bot.bot import BotConfig, ConversationContext
from bot.wapp_bot import run_bot, send_buttons, send_list, make_send_photo

MODEL = "gpt-4o"
PHOTOS_DIR = os.path.join(os.path.join(os.path.dirname(__file__), "data", "photos"), "*.jpg")  # Could use "*.{jpg,png,gif}" for multiple types

# Initialize HTTP client with auto-generated tools
http_client = ToolEnabledHttpClient(fastapi_app, base_url="http://localhost:8000")
http_client.register_endpoints([get_users, get_user, create_user, update_user, delete_user])

SYSTEM_PROMPT = (
    "You are a helpful assistant that can manage a user database. "
    "Use the available tools to help users with their requests. "
    "Be honest about your capabilities - if a tool call fails, tell the user truthfully. "
    "For sensitive actions like deleting a user, use send_buttons to confirm first. "
    "When presenting multiple choices, prefer send_buttons (up to 3) or send_list (4-10) over plain text lists. "
    "Be friendly and concise.\n\n"
    "Current context:\n"
    "- Current time: {current_time}\n"
    "- User ID (for CRUD operations): {user_id}\n"
)


def build_system_prompt(context: ConversationContext) -> str:
    """Build dynamic system prompt with current user context - regenerated on every request."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return SYSTEM_PROMPT.format(
        user_id=context.user_id,
        current_time=now
    )


# Admin users get full access to all tools
ADMIN_IDS = {"50766180742"}  # WhatsApp IDs with full tool access
NON_ADMIN_TOOLS = {"get_users", "get_user"}  # Non-admins only get read access

async def tool_factory(context: ConversationContext) -> dict:
    """Build tools for this user's conversation - role-based access control."""
    
    user_id = context.user_id
    is_admin = user_id in ADMIN_IDS

    # UI tools available to all users
    ui_tools = [
        send_buttons,
        send_list,
        make_send_photo(PHOTOS_DIR, "photos"),
    ]
    
    if is_admin:
        # Admins get full tool access
        all_tools = ui_tools + http_client.get_all_tools()
    else:
        # Non-admins get read access plus personal profile tools
        read_tools = [t for t in http_client.get_all_tools() if t.name in NON_ADMIN_TOOLS]
        
        # Create wrapped tools for personal profile management
        # wrap_tool auto-injects user_id and can auto-generate or custom name/description
        get_my_profile = wrap_tool(
            original_method=http_client.get_client_method("get_user"),
            injected_params={"user_id": user_id},
            exposed_params={},  # No parameters - always fetches YOUR profile
            new_name="get_my_profile",
            new_description="Get YOUR profile information"
        )
        
        update_my_profile = wrap_tool(
            original_method=http_client.get_client_method("update_user"),
            injected_params={"user_id": user_id},
            exposed_params={"name": str, "email": str, "age": int},
            new_name="update_my_profile",
            new_description="Update YOUR profile (name, email, age). Does not allow updating another user's profile."
        )
        
        all_tools = ui_tools + read_tools + [get_my_profile, update_my_profile]
    
    return {
        "mcp_servers": [],  # No MCP server needed
        "tools": all_tools
    }


config = BotConfig(
    system_prompt=build_system_prompt,  # Dynamic prompt with user_id and timestamp
    tool_factory=tool_factory,
    model=MODEL,
    agent_name="User Database Assistant",
    max_history_turns=20,  # Keep last 20 conversation turns
)


if __name__ == "__main__":
    run_bot(config)
