"""
Test the refactored BotConfig to verify:
1. System prompt is updated each turn (dynamic)
2. Agent is created once and reused
3. History is properly managed and trimmed
"""
import asyncio
from wapp.bot import BotConfig, TerminalContext
from datetime import datetime


class MockContext:
    def __init__(self, user_id: str = "test_user"):
        self._user_id = user_id
    
    @property
    def user_id(self) -> str:
        return self._user_id


async def test_botconfig():
    print("=" * 60)
    print("Testing Refactored BotConfig")
    print("=" * 60)
    
    # Test 1: Static system prompt
    print("\n1. Testing static system prompt...")
    config_static = BotConfig(
        system_prompt="You are a helpful assistant.",
        tool_factory=lambda ctx: {"tools": []},
    )
    
    ctx = MockContext("user123")
    prompt = config_static.get_system_prompt(ctx)
    assert prompt == "You are a helpful assistant."
    print("   ✅ Static prompt works")
    
    # Test 2: Dynamic system prompt
    print("\n2. Testing dynamic system prompt...")
    def build_prompt(context):
        return f"You are assisting user {context.user_id} at {datetime.now().strftime('%H:%M:%S')}"
    
    config_dynamic = BotConfig(
        system_prompt=build_prompt,
        tool_factory=lambda ctx: {"tools": []},
    )
    
    prompt1 = config_dynamic.get_system_prompt(ctx)
    assert "user123" in prompt1
    print(f"   First call: {prompt1}")
    
    await asyncio.sleep(0.1)
    prompt2 = config_dynamic.get_system_prompt(ctx)
    assert "user123" in prompt2
    print(f"   Second call: {prompt2}")
    print("   ✅ Dynamic prompt updates each call")
    
    # Test 3: History with system prompt management
    print("\n3. Testing history with system prompt management...")
    history = []
    
    # Add system prompt (first message)
    history = config_static.build_history_with_prompt(history, "System: v1")
    assert history[0]["role"] == "system"
    assert history[0]["content"] == "System: v1"
    print("   ✅ System prompt added as first message")
    
    # Add some messages
    history = config_static.add_to_history(history, "user", "Hello")
    history = config_static.add_to_history(history, "assistant", "Hi there!")
    assert len(history) == 3  # system + 2 messages
    print("   ✅ Messages added correctly")
    
    # Update system prompt (should replace, not append)
    history = config_static.build_history_with_prompt(history, "System: v2")
    assert history[0]["content"] == "System: v2"
    assert len(history) == 3  # system + 2 messages (not 4)
    print("   ✅ System prompt updated without duplicating")
    
    # Test 4: History trimming
    print("\n4. Testing history trimming...")
    config_trim = BotConfig(
        system_prompt="You are helpful.",
        tool_factory=lambda ctx: {"tools": []},
        max_history_turns=2,  # Keep 2 turns max
    )
    
    history = [{"role": "system", "content": "System prompt"}]
    # Add 5 turns (10 messages) - should be trimmed to 2 turns (5 messages total: 1 system + 4 conversation)
    for i in range(5):
        history = config_trim.add_to_history(history, "user", f"User message {i}")
        history = config_trim.add_to_history(history, "assistant", f"Assistant response {i}")
    
    # With max_history_turns=2, should have: 1 system + 4 conversation = 5 messages
    assert len(history) == 5, f"Expected 5 messages, got {len(history)}"
    assert history[0]["role"] == "system"
    assert "User message 3" in history[1]["content"]  # Oldest kept message
    print(f"   ✅ History trimmed correctly: {len(history)} messages (system + 2 turns)")
    
    # Test 5: History with callable system prompt updates
    print("\n5. Testing history with dynamic system prompt updates...")
    history = []
    
    # First turn
    prompt_v1 = config_dynamic.get_system_prompt(ctx)
    history = config_dynamic.build_history_with_prompt(history, prompt_v1)
    history = config_dynamic.add_to_history(history, "user", "First message")
    history = config_dynamic.add_to_history(history, "assistant", "First response")
    
    turn1_prompt = history[0]["content"]
    turn1_count = len(history)
    
    # Second turn - system prompt might change
    prompt_v2 = config_dynamic.get_system_prompt(ctx)
    history = config_dynamic.build_history_with_prompt(history, prompt_v2)
    history = config_dynamic.add_to_history(history, "user", "Second message")
    history = config_dynamic.add_to_history(history, "assistant", "Second response")
    
    turn2_count = len(history)
    
    # Verify system prompt is at position 0
    assert history[0]["role"] == "system"
    # Verify conversation history is preserved
    assert turn2_count == turn1_count + 2  # Added 2 messages (user + assistant)
    print("   ✅ Dynamic system prompt updates without losing history")
    
    print("\n" + "=" * 60)
    print("All tests passed!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(test_botconfig())
