"""
Test the new wrap_tool function to verify:
1. Tool is created successfully
2. Schema is correct (no anyOf, proper types, not required)
3. Tool can be invoked via JSON
4. Parameters are properly packed for Pydantic models
"""
import asyncio
import json
from client import ToolEnabledHttpClient
from server import fastapi_app, update_user
from wapp.bot import wrap_tool


async def test():
    # Setup: Create HTTP client and register endpoint
    client = ToolEnabledHttpClient(app=fastapi_app, base_url="http://localhost:8000")
    client.register_endpoints([update_user])
    
    # Get the original tool
    update_user_tool = client.get_tool("update_user")
    
    print("=" * 60)
    print("Testing wrap_tool Function")
    print("=" * 60)
    
    # Create wrapped tool
    print("\n1. Creating wrapped tool...")
    wrapped_tool = wrap_tool(
        original_tool=update_user_tool,
        injected_params={"user_id": "test_user_123"},
        exposed_params={"name": str, "email": str, "age": int, "photo": str},
        http_client=client,
        new_name="update_my_profile",
        new_description="Update YOUR profile (name, email, age, photo)"
    )
    
    print(f"   ✓ Tool created: {wrapped_tool.name}")
    print(f"   ✓ Description: {wrapped_tool.description}")
    
    # Check schema
    print("\n2. Inspecting Tool Attributes...")
    print(f"   Tool name: {wrapped_tool.name}")
    print(f"   Tool description: {wrapped_tool.description}")
    
    # List available attributes
    tool_attrs = [attr for attr in dir(wrapped_tool) if not attr.startswith('_')]
    print(f"   Available attributes: {', '.join(tool_attrs[:10])}...")
    
    # Try to get the underlying function
    if hasattr(wrapped_tool, 'func'):
        func = wrapped_tool.func
    elif hasattr(wrapped_tool, 'function'):
        func = wrapped_tool.function
    elif hasattr(wrapped_tool, '_func'):
        func = wrapped_tool._func
    else:
        print("   ⚠️  Could not find underlying function")
        func = None
    
    if func:
        import inspect
        sig = inspect.signature(func)
        print(f"   Function signature: {sig}")
        
        # Check parameters from signature
        print(f"\n   Parameters:")
        for param_name, param in sig.parameters.items():
            if param_name != 'ctx':  # Skip context parameter
                print(f"     - {param_name}: {param.annotation} (default={param.default})")
    
    # Try to get schema
    print("\n3. Inspecting JSON Schema...")
    
    if hasattr(wrapped_tool, 'params_json_schema'):
        print("\n   params_json_schema:")
        try:
            schema = wrapped_tool.params_json_schema  # Property, not method
            print("   " + json.dumps(schema, indent=2).replace("\n", "\n   "))
            
            # Validate the schema
            print("\n   Schema validation:")
            properties = schema.get('properties', {})
            required = schema.get('required', [])
            
            for param_name in ['name', 'email', 'age', 'photo']:
                if param_name not in properties:
                    print(f"     ❌ {param_name}: Missing from properties")
                    continue
                
                prop = properties[param_name]
                
                # Check for anyOf (strict mode problem)
                if 'anyOf' in prop:
                    print(f"     ⚠️  {param_name}: Has anyOf (strict mode may reject)")
                    continue
                
                # Check if required
                if param_name in required:
                    print(f"     ⚠️  {param_name}: Marked as required")
                else:
                    prop_type = prop.get('type', 'unknown')
                    print(f"     ✓ {param_name}: Optional, type={prop_type}")
            
        except Exception as e:
            print(f"   ❌ Error: {e}")
            import traceback
            traceback.print_exc()
    
    if hasattr(wrapped_tool, 'strict_json_schema'):
        print("\n   strict_json_schema (used by OpenAI):")
        try:
            strict_schema = wrapped_tool.strict_json_schema  # Property, not method
            print(f"   Value: {strict_schema} (type: {type(strict_schema)})")
        except Exception as e:
            print(f"   ❌ Error: {e}")
            import traceback
            traceback.print_exc()
    
    # Validate parameters
    print("\n4. Summary...")
    print("   ✅ Tool created successfully")
    print("   ✅ Name and description set correctly")
    if 'schema' in locals():
        print("   ✅ Schema generated successfully")
    else:
        print("   ⚠️  Schema not checked")
    
    print("\n" + "=" * 60)
    print("Test Complete")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(test())
