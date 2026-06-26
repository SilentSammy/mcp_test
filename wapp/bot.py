"""
Generic LLM-based chatbot runtime with MCP integration.

Channel-agnostic: works with any message transport (WhatsApp, terminal, email, etc.)
as long as you provide a conversation context that implements basic message I/O.

Domain-agnostic: business logic lives in the MCP server and BotConfig.
The tool_factory allows complete flexibility in how tools are sourced and configured.
"""
import traceback
import json
from dataclasses import dataclass, field
from typing import Callable, Protocol, Any, Optional

from agents import Agent, Runner, function_tool, RunContextWrapper


# --------------------------------------------------------------------------- #
# Tool Wrapper Utility
# --------------------------------------------------------------------------- #

def wrap_tool(
    original_tool,
    injected_params: dict,
    exposed_params: dict[str, type],
    http_client,
    new_name: str,
    new_description: str
):
    """
    Wrap an existing FunctionTool to auto-inject parameters and expose only selected parameters.
    
    This creates a new tool that wraps an existing HTTP client method, automatically injecting
    certain parameters (like user_id) while exposing others to the LLM.
    
    Args:
        original_tool: The original FunctionTool to wrap
        injected_params: Dict of parameters to auto-inject (e.g., {"user_id": "123"})
        exposed_params: Dict of parameter names to types that LLM can modify
                       (e.g., {"name": str, "email": str, "age": int, "photo": str})
        http_client: ToolEnabledHttpClient instance to get the original method
        new_name: New name for the wrapped tool
        new_description: New description for LLM
    
    Returns:
        A FunctionTool that the LLM can call with only exposed_params visible
    
    Example:
        update_my_profile = wrap_tool(
            original_tool=update_user_tool,
            injected_params={"user_id": "123"},
            exposed_params={"name": str, "email": str, "age": int, "photo": str},
            http_client=client,
            new_name="update_my_profile",
            new_description="Update YOUR profile (name, email, age, photo)"
        )
    """
    import inspect
    from pydantic import BaseModel
    
    # Get the tool name from the original tool
    tool_name = getattr(original_tool, 'name', None)
    if not tool_name:
        raise ValueError("Original tool must have a 'name' attribute")
    
    # Create the wrapper function
    async def wrapped_tool_func(ctx: RunContextWrapper, **kwargs) -> str:
        """Wrapped tool with auto-injected and exposed parameters."""
        
        # Filter kwargs to only include exposed params with non-None values
        filtered_kwargs = {k: v for k, v in kwargs.items() if k in exposed_params and v is not None}
        
        # Start with injected params
        call_params = injected_params.copy()
        
        # Get original method
        if not http_client or not tool_name:
            return "Error: Configuration missing"
        
        original_method = http_client.get_client_method(tool_name)
        if not original_method:
            return f"Error: Tool not found: {tool_name}"
        
        # Inspect original signature to detect Pydantic models
        original_sig = inspect.signature(original_method)
        
        # Pack parameters into Pydantic model if needed
        for param_name, param in original_sig.parameters.items():
            if param_name not in injected_params:
                param_type = param.annotation
                if param_type != inspect.Parameter.empty:
                    try:
                        if isinstance(param_type, type) and issubclass(param_type, BaseModel):
                            # Pack all exposed params into the Pydantic model
                            model_data = {}
                            for exposed_param in exposed_params:
                                if exposed_param in filtered_kwargs:
                                    model_data[exposed_param] = filtered_kwargs[exposed_param]
                                else:
                                    model_data[exposed_param] = None
                            call_params[param_name] = model_data
                            # Remove from filtered_kwargs since we packed them
                            for exposed_param in list(filtered_kwargs.keys()):
                                filtered_kwargs.pop(exposed_param, None)
                            break
                    except TypeError:
                        pass
        
        # Add remaining params (for endpoints without Pydantic models)
        for param_name, param_value in filtered_kwargs.items():
            if param_name not in call_params:
                call_params[param_name] = param_value
        
        # Call the original method
        try:
            result = await original_method(**call_params)
            return f"✓ Success: {result}"
        except Exception as e:
            import traceback
            return f"Error: {type(e).__name__}: {str(e)}\n{traceback.format_exc()}"
    
    # Manually set the function signature with explicit parameters for proper schema generation
    # Note: Using param_type directly (not Optional) to avoid anyOf in schema
    # Parameters will be marked as required but have default None
    sig_params = [
        inspect.Parameter('ctx', inspect.Parameter.POSITIONAL_OR_KEYWORD, annotation=RunContextWrapper)
    ]
    for param_name, param_type in exposed_params.items():
        sig_params.append(
            inspect.Parameter(
                param_name, 
                inspect.Parameter.KEYWORD_ONLY, 
                default=None, 
                annotation=param_type
            )
        )
    wrapped_tool_func.__signature__ = inspect.Signature(sig_params, return_annotation=str)
    
    # Create and return the FunctionTool
    return function_tool(
        name_override=new_name,
        description_override=new_description
    )(wrapped_tool_func)


def make_tool_filter(allowed_tools: set[str] | None = None):
    """
    Create a tool filter function for MCP servers.
    
    Args:
        allowed_tools: Set of allowed tool names. If None, all tools allowed.
    
    Returns:
        A filter function suitable for MCPServerStreamableHttp.tool_filter
    
    Example:
        # Allow all tools (for admins)
        admin_filter = make_tool_filter(None)
        
        # Allow only specific tools (for non-admins)
        non_admin_filter = make_tool_filter({"get_users_users_get", "get_user_users__user_id__get"})
        
        mcp_server = MCPServerStreamableHttp(..., tool_filter=admin_filter if is_admin else non_admin_filter)
    """
    def tool_filter(ctx, tool) -> bool:
        if allowed_tools is None:
            return True  # No restrictions
        return tool.name in allowed_tools
    return tool_filter




@dataclass
class UserMessage:
    """
    A message received from the user.
    
    Can contain text and optionally media attachments (images, files, audio, etc.).
    Channels can return simple strings or UserMessage objects for richer content.
    """
    text: str
    # Placeholder for future media support
    # media: list[tuple[str, bytes, str]] = field(default_factory=list)
    # Format: [(filename, data, mime_type), ...]


class ConversationContext(Protocol):
    """
    Protocol for conversation contexts - implement this for any channel.
    
    This defines the minimal interface needed for a bot to communicate
    with users through any channel (WhatsApp, terminal, email, etc.)
    """
    
    async def send_message(self, text: str) -> None:
        """Send a text message to the user."""
        ...
    
    async def wait_for_message(self) -> str | UserMessage:
        """
        Wait for and return the next message from the user.
        
        Can return either a simple string (text only) or a UserMessage object
        (for richer content like images, files, etc.).
        """
        ...
    
    @property
    def user_id(self) -> str:
        """Unique identifier for the user in this conversation."""
        ...


class TerminalContext:
    def __init__(self, user_id: str = "terminal_user"):
        self._user_id = user_id
    
    async def send_message(self, text: str) -> None:
        print(f"\n🤖 Assistant: {text}\n")
    
    async def wait_for_message(self) -> str:
        return input("👤 You: ")
    
    @property
    def user_id(self) -> str:
        return self._user_id


@dataclass
class BotConfig:
    """Configuration for the generic bot runtime."""
    system_prompt: str | Callable[[ConversationContext], str]
    """
    System prompt - can be static string or callable that takes ConversationContext.
    
    If callable, it's evaluated once per conversation start to allow dynamic content
    like user_id, datetime, etc.
    """
    tool_factory: Callable[[ConversationContext], dict[str, Any]]
    """
    Factory function that builds tools for a conversation.
    
    Signature: async def tool_factory(context: ConversationContext) -> dict
    
    Returns dict with:
        - "mcp_servers": list of MCP server instances (optional, default [])
        - "tools": list of function_tool instances (optional, default [])
    
    The factory has full access to the conversation context, allowing:
    - Per-user tool customization (based on context.user_id)
    - Dynamic MCP server selection
    - Role-based access control
    - Multi-channel tool variations
    """
    model: str = "gpt-4o"
    agent_name: str = "Assistant"
    max_history_turns: int | None = None
    """
    Maximum number of conversation turns (user+assistant pairs) to keep in history.
    None = unlimited. Older turns are trimmed when limit is exceeded.
    Example: max_history_turns=10 keeps last 10 user messages + 10 assistant responses.
    """
    context_builder: Callable[[ConversationContext], str] | None = None
    """
    Optional function that builds dynamic context to inject before each user message.
    
    Signature: def context_builder(context: ConversationContext) -> str
    
    Returns a string with current context (e.g., "Current user: {user_id}, Time: {now}")
    This context is prepended to each user message for real-time awareness.
    """


async def run_conversation(config: BotConfig, context: ConversationContext):
    """
    Run a single conversation with the given context.
    
    This is the core bot loop - it works with any channel as long as the context
    implements the ConversationContext protocol (send_message, wait_for_message, user_id).
    
    The tool_factory is called once at the start to build the agent's tools based
    on the conversation context (user ID, channel, etc.).
    
    If system_prompt is callable, it's regenerated on every request with current context.
    
    Args:
        config: Bot configuration (prompts, model, tool factory)
        context: Channel-specific conversation context
    """
    print(f"New conversation with {context.user_id}")
    
    # Build tools for this specific conversation (once at start)
    tool_config = await config.tool_factory(context)
    mcp_server_contexts = tool_config.get("mcp_servers", [])
    tools = tool_config.get("tools", [])
    
    # Enter all MCP server context managers
    async_contexts = []
    mcp_servers = []
    try:
        for mcp_ctx in mcp_server_contexts:
            entered = await mcp_ctx.__aenter__()
            async_contexts.append(mcp_ctx)
            mcp_servers.append(entered)
        
        # Note: Agent will be created/updated per-request if system_prompt is callable
        agent = None
        system_instructions = None
        
        history = []
        
        while True:
            try:
                user_msg = await context.wait_for_message()
                if not user_msg:
                    continue
                
                # Handle string, UserMessage, or any object with .text attribute
                if isinstance(user_msg, str):
                    text = user_msg
                elif hasattr(user_msg, 'text'):
                    text = user_msg.text
                else:
                    text = str(user_msg)
                
                if not text:
                    continue
                
                # Regenerate system prompt if it's callable (for dynamic context)
                if callable(config.system_prompt):
                    new_instructions = config.system_prompt(context)
                    # Only recreate agent if instructions changed or it's the first time
                    if agent is None or new_instructions != system_instructions:
                        system_instructions = new_instructions
                        agent = Agent(
                            name=config.agent_name,
                            instructions=system_instructions,
                            model=config.model,
                            mcp_servers=mcp_servers,
                            tools=tools,
                        )
                        print(f"[AGENT] Updated system prompt")
                elif agent is None:
                    # Static system prompt - create agent once
                    system_instructions = config.system_prompt
                    agent = Agent(
                        name=config.agent_name,
                        instructions=system_instructions,
                        model=config.model,
                        mcp_servers=mcp_servers,
                        tools=tools,
                    )
                
                # Inject dynamic context before user message if configured
                if config.context_builder:
                    context_info = config.context_builder(context)
                    if context_info:
                        # Add context as a system message
                        history.append({"role": "system", "content": context_info})
                
                history.append({"role": "user", "content": text})
                
                print(f"[AGENT] Running with {len(agent.tools)} function tools + {len(mcp_servers)} MCP server(s)")
                result = await Runner.run(agent, input=history, context=context)
                
                # Debug: Log tool calls
                if hasattr(result, 'messages'):
                    for msg in result.messages:
                        if hasattr(msg, 'tool_calls') and msg.tool_calls:
                            for tc in msg.tool_calls:
                                print(f"[TOOL CALL] {tc.function.name}({tc.function.arguments})")
                        if hasattr(msg, 'tool_call_results') and msg.tool_call_results:
                            for tcr in msg.tool_call_results:
                                print(f"[TOOL RESULT] {tcr.tool_call_id}: {tcr.content[:200]}..." if len(tcr.content) > 200 else f"[TOOL RESULT] {tcr.tool_call_id}: {tcr.content}")
                
                history = result.to_input_list()
                
                # Trim history if max_history_turns is set
                if config.max_history_turns:
                    # Each turn = 1 user message + 1 assistant message = 2 messages
                    max_messages = config.max_history_turns * 2
                    if len(history) > max_messages:
                        # Keep the most recent messages
                        history = history[-max_messages:]
                        print(f"[HISTORY] Trimmed to last {config.max_history_turns} turns ({len(history)} messages)")
                
                await context.send_message(result.final_output)
                
            except Exception as e:
                print(f"Error: {e}")
                traceback.print_exc()
                await context.send_message("Sorry, something went wrong. Please try again.")
    
    finally:
        # Clean up all MCP server context managers
        for mcp_ctx in reversed(async_contexts):
            try:
                await mcp_ctx.__aexit__(None, None, None)
            except Exception as e:
                print(f"Error closing MCP context: {e}")


# --------------------------------------------------------------------------- #
# Terminal demo
# --------------------------------------------------------------------------- #

if __name__ == "__main__":
    import asyncio
    from dotenv import load_dotenv
    from agents import function_tool
    from datetime import datetime
    
    load_dotenv()
    
    # Demo: simple shopping list tools
    shopping_list = ["milk", "eggs", "bread"]
    
    @function_tool
    def add_item(item: str) -> str:
        """Add an item to the shopping list."""
        shopping_list.append(item)
        return f"Added '{item}' to the list."
    
    @function_tool
    def remove_item(item: str) -> str:
        """Remove an item from the shopping list."""
        if item in shopping_list:
            shopping_list.remove(item)
            return f"Removed '{item}' from the list."
        return f"'{item}' not found in the list."
    
    @function_tool
    def list_items() -> str:
        """Show all items in the shopping list."""
        if not shopping_list:
            return "The shopping list is empty."
        return "Shopping list:\n" + "\n".join(f"• {item}" for item in shopping_list)
    
    @function_tool
    def clear_list() -> str:
        """Clear the entire shopping list."""
        count = len(shopping_list)
        shopping_list.clear()
        return f"Cleared {count} item(s) from the list."
    
    # Tool factory for terminal demo
    async def terminal_tool_factory(context: ConversationContext) -> dict:
        return {
            "tools": [add_item, remove_item, list_items, clear_list]
        }
    
    # Dynamic system prompt with current time
    def build_terminal_prompt(context: ConversationContext) -> str:
        now = datetime.now().strftime("%H:%M:%S")
        return (
            f"You are a helpful shopping list assistant (Current time: {now}). "
            "You can add items, remove items, show the list, and clear it. "
            "Be friendly and concise."
        )
    
    # Configure and run the bot
    config = BotConfig(
        system_prompt=build_terminal_prompt,  # Dynamic prompt updated per-request
        model="gpt-4o-mini",
        tool_factory=terminal_tool_factory,
        agent_name="Shopping Assistant",
        max_history_turns=10,  # Keep last 10 turns
    )
    
    print("=" * 60)
    print("Terminal Bot Demo - Shopping List Assistant")
    print("=" * 60)
    print("Features: History limited to 10 turns, dynamic time-aware prompts")
    print("Type your messages and press Enter. Ctrl+C to exit.\n")
    
    context = TerminalContext()
    
    try:
        asyncio.run(run_conversation(config, context))
    except KeyboardInterrupt:
        print("\n\n👋 Goodbye!")
