import asyncio
from wapp.bot import ConversationContext
import ai_convo

class MockContext(ConversationContext):
    def __init__(self, user_id):
        self._user_id = user_id
    
    async def send_message(self, text: str):
        pass
    
    async def wait_for_message(self) -> str | None:
        return None
    
    @property
    def user_id(self) -> str:
        return self._user_id

async def test_access_control():
    """Test role-based access control"""
    
    # Test admin user
    admin_context = MockContext("50766180742")
    admin_tools = await ai_convo.tool_factory(admin_context)
    admin_tool_names = [t.name for t in admin_tools['tools']]
    
    print("ADMIN USER (50766180742):")
    print(f"  Tools: {admin_tool_names}")
    print(f"  Count: {len(admin_tool_names)}")
    print(f"  Has get_users: {'get_users' in admin_tool_names}")
    print(f"  Has create_user: {'create_user' in admin_tool_names}")
    print(f"  Has update_user: {'update_user' in admin_tool_names}")
    print(f"  Has delete_user: {'delete_user' in admin_tool_names}")
    print()
    
    # Test non-admin user
    user_context = MockContext("9999999999")
    user_tools = await ai_convo.tool_factory(user_context)
    user_tool_names = [t.name for t in user_tools['tools']]
    
    print("NON-ADMIN USER (9999999999):")
    print(f"  Tools: {user_tool_names}")
    print(f"  Count: {len(user_tool_names)}")
    print(f"  Has get_users: {'get_users' in user_tool_names}")
    print(f"  Has create_user: {'create_user' in user_tool_names}")
    print(f"  Has update_user: {'update_user' in user_tool_names}")
    print(f"  Has delete_user: {'delete_user' in user_tool_names}")
    print()
    
    # Verify access control
    if 'get_users' in admin_tool_names and 'create_user' in admin_tool_names:
        print("✅ Admin has full access")
    else:
        print("❌ Admin missing tools")
    
    if 'get_users' in user_tool_names and 'create_user' not in user_tool_names:
        print("✅ Non-admin has limited access (only get_users)")
    else:
        print("❌ Non-admin access control failed")

asyncio.run(test_access_control())
