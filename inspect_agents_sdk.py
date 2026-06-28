"""
Inspect agents SDK internals to determine if FunctionTool exposes the underlying method.
"""
import inspect
from agents import function_tool, RunContextWrapper


async def sample_method(ctx: RunContextWrapper, user_id: int, name: str) -> str:
    """Sample method for inspection."""
    return f"User {user_id}: {name}"


# Create the tool
sample_tool = function_tool()(sample_method)

print("=" * 70)
print("Inspecting FunctionTool Object")
print("=" * 70)

# 1. Check type and class hierarchy
print(f"\nType: {type(sample_tool)}")
print(f"Class: {sample_tool.__class__.__name__}")
print(f"MRO: {[c.__name__ for c in sample_tool.__class__.__mro__]}")

# 2. List all attributes and methods
print("\nAll attributes and methods:")
attrs = dir(sample_tool)
for attr in sorted(attrs):
    if not attr.startswith('_'):
        print(f"  - {attr}")

# 3. Check for common wrapping patterns
print("\nChecking for wrapped method patterns:")
wrapped_checks = [
    '__wrapped__',
    '_wrapped',
    'func',
    '__func__',
    '_func',
    'function',
    '_function',
    'method',
    '_method',
    '__original__',
    '_original',
    'impl',
    '_impl',
]
for attr_name in wrapped_checks:
    if hasattr(sample_tool, attr_name):
        attr = getattr(sample_tool, attr_name)
        print(f"  ✓ Found {attr_name}: {type(attr)}")
        if callable(attr):
            sig = inspect.signature(attr)
            print(f"    Signature: {sig}")

# 4. Try to find the original signature
print("\nSignature Analysis:")
try:
    sig = inspect.signature(sample_tool)
    print(f"  Tool signature: {sig}")
except Exception as e:
    print(f"  Error getting signature: {e}")

# 5. Check if it's callable
print(f"\nCallable: {callable(sample_tool)}")

# 6. Check for name and description (tool-specific)
print("\nTool-specific attributes:")
tool_attrs = ['name', 'description', 'strict_json_schema']
for attr_name in tool_attrs:
    if hasattr(sample_tool, attr_name):
        attr = getattr(sample_tool, attr_name)
        print(f"  ✓ {attr_name}: {attr}")

# 7. Inspect private attributes more deeply
print("\nPrivate attributes (single underscore):")
private_attrs = [attr for attr in dir(sample_tool) if attr.startswith('_') and not attr.startswith('__')]
for attr_name in private_attrs[:10]:  # Limit to first 10
    try:
        attr = getattr(sample_tool, attr_name)
        attr_type = type(attr).__name__
        if callable(attr):
            print(f"  {attr_name}: <callable> ({attr_type})")
        else:
            print(f"  {attr_name}: {repr(attr)[:50]}")
    except Exception as e:
        print(f"  {attr_name}: Error - {e}")

# 8. Try to reconstruct the original function
print("\nAttempting to extract original method:")
original = None
if hasattr(sample_tool, '__wrapped__'):
    original = sample_tool.__wrapped__
    print("  ✓ Found via __wrapped__")
elif hasattr(sample_tool, 'func'):
    original = sample_tool.func
    print("  ✓ Found via func")
elif hasattr(sample_tool, '__func__'):
    original = sample_tool.__func__
    print("  ✓ Found via __func__")
else:
    # Try to get from closure
    if hasattr(sample_tool, '__closure__') and sample_tool.__closure__:
        print(f"  Closure cells: {len(sample_tool.__closure__)}")
        for i, cell in enumerate(sample_tool.__closure__):
            try:
                content = cell.cell_contents
                if callable(content):
                    print(f"    Cell {i}: <callable> {type(content).__name__}")
                else:
                    print(f"    Cell {i}: {type(content).__name__}")
            except ValueError:
                print(f"    Cell {i}: <empty>")

if original and callable(original):
    print(f"\nOriginal method callable: Yes")
    print(f"Original signature: {inspect.signature(original)}")
else:
    print(f"\nOriginal method callable: No - Option 2 not viable")

# 9. Summary
print("\n" + "=" * 70)
print("CONCLUSION")
print("=" * 70)
if hasattr(sample_tool, '__wrapped__'):
    print("✅ Option 2 IS VIABLE: FunctionTool has __wrapped__ attribute")
    print("   Can extract original method via: tool.__wrapped__")
elif original and callable(original):
    print("✅ Option 2 IS VIABLE: Original method is accessible")
    print(f"   Can extract via: tool.{[a for a in ['func', '__func__', '_original'] if hasattr(sample_tool, a)][0]}")
else:
    print("❌ Option 2 NOT VIABLE: Cannot reliably extract underlying method")
    print("   Recommend Option 1: Pass method directly")

print("=" * 70)
