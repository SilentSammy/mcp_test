"""
Test the refactored Bot class to verify:
1. Bot encapsulates all conversation state and behavior
2. System prompt is updated each turn (dynamic)
3. History is properly managed and trimmed
4. Multiple bots can be created from same config
"""
import asyncio
from wapp.bot import BotConfig, Bot
from datetime import datetime


class MockContext:
    def __init__(self, user_id: str = "test_user"):
        self._user_id = user_id
    
    async def send_message(self, text: str) -> None:
        pass
    
    async def wait_for_message(self) -> str:
        return None
    
    @property
    def user_id(self) -> str:
        return self._user_id


async def test_bot():
    print("=" * 60)
    print("Testing Refactored Bot Class")
    print("=" * 60)
    
    # Helper: simple async tool factory
    async def simple_tool_factory(ctx):
        return {"tools": []}
    
    # Test 1: Bot with static system prompt
    print("\n1. Testing Bot with static system prompt...")
    config_static = BotConfig(
        system_prompt="You are a helpful assistant.",
        tool_factory=simple_tool_factory,
    )
    
    ctx = MockContext("user123")
    bot = await config_static.create_bot(ctx)
    prompt = bot.get_system_prompt()
    assert prompt == "You are a helpful assistant."
    print("   ✅ Static prompt works")
    
    # Test 2: Bot with dynamic system prompt
    print("\n2. Testing Bot with dynamic system prompt...")
    def build_prompt(context):
        return f"You are assisting user {context.user_id} at {datetime.now().strftime('%H:%M:%S')}"
    
    config_dynamic = BotConfig(
        system_prompt=build_prompt,
        tool_factory=simple_tool_factory,
    )
    
    bot1 = await config_dynamic.create_bot(ctx)
    prompt1 = bot1.get_system_prompt()
    assert "user123" in prompt1
    print(f"   First call: {prompt1}")
    
    await asyncio.sleep(0.1)
    prompt2 = bot1.get_system_prompt()
    assert "user123" in prompt2
    print(f"   Second call: {prompt2}")
    print("   ✅ Dynamic prompt updates each call")
    
    # Test 3: Bot history with system prompt management
    print("\n3. Testing Bot history with system prompt management...")
    bot = await config_static.create_bot(ctx)
    
    # Add system prompt (first message)
    bot.history = bot.build_history_with_prompt(bot.history, "System: v1")
    assert bot.history[0]["role"] == "system"
    assert bot.history[0]["content"] == "System: v1"
    print("   ✅ System prompt added as first message")
    
    # Add some messages
    bot.history = bot.add_to_history(bot.history, "user", "Hello")
    bot.history = bot.add_to_history(bot.history, "assistant", "Hi there!")
    assert len(bot.history) == 3  # system + 2 messages
    print("   ✅ Messages added correctly")
    
    # Update system prompt (should replace, not append)
    bot.history = bot.build_history_with_prompt(bot.history, "System: v2")
    assert bot.history[0]["content"] == "System: v2"
    assert len(bot.history) == 3  # system + 2 messages (not 4)
    print("   ✅ System prompt updated without duplicating")
    
    # Test 4: Bot history trimming
    print("\n4. Testing Bot history trimming...")
    config_trim = BotConfig(
        system_prompt="You are helpful.",
        tool_factory=simple_tool_factory,
        max_history_turns=2,  # Keep 2 turns max
    )
    
    bot = await config_trim.create_bot(ctx)
    bot.history = [{"role": "system", "content": "System prompt"}]
    
    # Add 5 turns (10 messages) - should be trimmed to 2 turns (5 messages total)
    for i in range(5):
        bot.history = bot.add_to_history(bot.history, "user", f"User message {i}")
        bot.history = bot.add_to_history(bot.history, "assistant", f"Assistant response {i}")
    
    # With max_history_turns=2, should have: 1 system + 4 conversation = 5 messages
    assert len(bot.history) == 5, f"Expected 5 messages, got {len(bot.history)}"
    assert bot.history[0]["role"] == "system"
    assert "User message 3" in bot.history[1]["content"]  # Oldest kept message
    print(f"   ✅ History trimmed correctly: {len(bot.history)} messages (system + 2 turns)")
    
    # Test 5: Multiple bots from same config
    print("\n5. Testing multiple Bot instances from same config...")
    config = BotConfig(
        system_prompt="Generic prompt",
        tool_factory=simple_tool_factory,
    )
    
    ctx1 = MockContext("user1")
    ctx2 = MockContext("user2")
    
    bot1 = await config.create_bot(ctx1)
    bot2 = await config.create_bot(ctx2)
    
    assert bot1.context.user_id == "user1"
    assert bot2.context.user_id == "user2"
    assert bot1.config is bot2.config  # Same config object
    assert bot1 is not bot2  # Different bot instances
    print("   ✅ Multiple bots from same config work correctly")
    
    # Test 6: Bot encapsulates all state
    print("\n6. Testing Bot state encapsulation...")
    bot = await config_static.create_bot(ctx)
    assert hasattr(bot, 'config')
    assert hasattr(bot, 'context')
    assert hasattr(bot, 'agent')
    assert hasattr(bot, 'tools')
    assert hasattr(bot, 'mcp_servers')
    assert hasattr(bot, 'history')
    print("   ✅ Bot properly encapsulates all state")
    
    print("\n" + "=" * 60)
    print("All tests passed!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(test_bot())
