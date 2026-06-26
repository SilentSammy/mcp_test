"""
Test that the wrapped tools are created correctly in ai_convo.py
"""
import asyncio
from ai_convo import tool_factory, ADMIN_IDS


class MockContext:
    def __init__(self, user_id):
        self._user_id = user_id
    
    @property
    def user_id(self):
        return self._user_id


async def test():
    print("=" * 60)
    print("Testing Wrapped Tools Integration")
    print("=" * 60)
    
    # Test admin user
    print("\n1. Testing ADMIN user...")
    admin_id = list(ADMIN_IDS)[0]
    admin_ctx = MockContext(admin_id)
    admin_tools = await tool_factory(admin_ctx)
    admin_tool_list = admin_tools["tools"]
    
    print(f"   Admin ID: {admin_id}")
    print(f"   Total tools: {len(admin_tool_list)}")
    print(f"   Tool names:")
    for tool in admin_tool_list:
        print(f"     - {tool.name}: {tool.description[:50]}...")
    
    # Verify admin has full access
    admin_tool_names = {t.name for t in admin_tool_list}
    expected_admin = {"get_users", "get_user", "create_user", "update_user", "delete_user", 
                     "send_buttons", "send_list", "send_photo"}
    
    if expected_admin.issubset(admin_tool_names):
        print("   ✅ Admin has all expected tools")
    else:
        missing = expected_admin - admin_tool_names
        print(f"   ❌ Admin missing tools: {missing}")
    
    # Test non-admin user
    print("\n2. Testing NON-ADMIN user...")
    non_admin_ctx = MockContext("non_admin_test_123")
    non_admin_tools = await tool_factory(non_admin_ctx)
    non_admin_tool_list = non_admin_tools["tools"]
    
    print(f"   Non-Admin ID: {non_admin_ctx.user_id}")
    print(f"   Total tools: {len(non_admin_tool_list)}")
    print(f"   Tool names:")
    for tool in non_admin_tool_list:
        print(f"     - {tool.name}: {tool.description[:60]}...")
    
    # Verify non-admin tools
    non_admin_tool_names = {t.name for t in non_admin_tool_list}
    expected_non_admin = {"get_users", "get_user", "get_my_profile", "update_my_profile",
                         "send_buttons", "send_list", "send_photo"}
    forbidden = {"create_user", "update_user", "delete_user"}
    
    if expected_non_admin.issubset(non_admin_tool_names):
        print("   ✅ Non-admin has all expected tools")
    else:
        missing = expected_non_admin - non_admin_tool_names
        print(f"   ❌ Non-admin missing tools: {missing}")
    
    if not forbidden.intersection(non_admin_tool_names):
        print("   ✅ Non-admin does NOT have forbidden tools")
    else:
        has_forbidden = forbidden.intersection(non_admin_tool_names)
        print(f"   ❌ Non-admin has forbidden tools: {has_forbidden}")
    
    # Test wrapped tools schema
    print("\n3. Testing wrapped tool schemas...")
    
    get_my_profile = next((t for t in non_admin_tool_list if t.name == "get_my_profile"), None)
    update_my_profile = next((t for t in non_admin_tool_list if t.name == "update_my_profile"), None)
    
    if get_my_profile:
        print(f"\n   get_my_profile:")
        print(f"     Description: {get_my_profile.description}")
        schema = get_my_profile.params_json_schema
        print(f"     Parameters: {list(schema.get('properties', {}).keys())}")
        if not schema.get('properties'):
            print("     ✅ No exposed parameters (auto-injects user_id)")
        else:
            print(f"     ⚠️  Has parameters: {list(schema['properties'].keys())}")
    else:
        print("   ❌ get_my_profile not found")
    
    if update_my_profile:
        print(f"\n   update_my_profile:")
        print(f"     Description: {update_my_profile.description}")
        schema = update_my_profile.params_json_schema
        params = list(schema.get('properties', {}).keys())
        print(f"     Parameters: {params}")
        
        expected_params = {"name", "email", "age"}
        if set(params) == expected_params:
            print("     ✅ Has correct parameters (name, email, age)")
        else:
            print(f"     ⚠️  Parameter mismatch. Expected: {expected_params}, Got: {set(params)}")
        
        # Check that user_id is NOT exposed
        if "user_id" not in params:
            print("     ✅ user_id is NOT exposed (auto-injected)")
        else:
            print("     ❌ user_id should not be exposed")
    else:
        print("   ❌ update_my_profile not found")
    
    print("\n" + "=" * 60)
    print("Test Complete")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(test())
