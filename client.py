"""
Auto-generated HTTP client from FastAPI server.

Takes a FastAPI app and endpoint functions, auto-generates:
- Client methods that make HTTP calls
- Function tools for LLM agents
"""
import httpx
import re
from functools import wraps
from inspect import Parameter, Signature
from typing import Callable, Optional
from fastapi import FastAPI

from agents import function_tool, RunContextWrapper


class ToolEnabledHttpClient:
    """Auto-generate HTTP client methods and tools from FastAPI endpoints"""
    
    def __init__(self, app: FastAPI, base_url: str = "http://localhost:8000"):
        """
        Initialize the client.
        
        Args:
            app: FastAPI application instance
            base_url: Base URL of the server (default: http://localhost:8000)
        """
        self.app = app
        self.base_url = base_url
        self.client_methods = {}
        self.tools = {}
        self._route_cache = {}
    
    def _find_route(self, endpoint_func):
        """Find FastAPI route for an endpoint function"""
        for r in self.app.routes:
            if hasattr(r, 'endpoint') and r.endpoint is endpoint_func:
                return r
        return None
    
    def make_client_method(self, endpoint_func) -> Callable:
        """
        Create a client method from a FastAPI endpoint function.
        
        This inspects the route to extract HTTP method, path, and parameters,
        then returns an async function that makes HTTP calls.
        """
        import inspect
        from types import FunctionType
        
        # Find the route for this endpoint
        route = self._find_route(endpoint_func)
        if not route:
            raise ValueError(f"Endpoint {endpoint_func.__name__} not found in app")
        
        # Extract HTTP method and path template
        http_method = list(route.methods)[0] if route.methods else 'GET'
        path_template = route.path
        
        # Extract path parameter names (e.g., {user_id})
        path_params = set(re.findall(r'\{(\w+)\}', path_template))
        
        # Get function name for reference
        func_name = endpoint_func.__name__
        
        # Get original signature
        original_sig = inspect.signature(endpoint_func)
        
        # Create the actual async method closure that captures all needed variables
        async def make_method():
            # This closure captures all variables from the enclosing scope
            async def client_method(**kwargs) -> dict:
                """Auto-generated HTTP client call"""
                try:
                    async with httpx.AsyncClient() as client:
                        # Build URL: format path with path parameters
                        url_params = {k: v for k, v in kwargs.items() if k in path_params}
                        url = self.base_url + path_template.format(**url_params)
                        
                        # Extract body parameters (everything except path params)
                        body_data = {k: v for k, v in kwargs.items() if k not in path_params}
                        
                        # Make HTTP call based on method
                        if http_method == 'GET':
                            response = await client.get(url, params=body_data if body_data else None)
                        elif http_method == 'POST':
                            response = await client.post(url, json=body_data if body_data else None)
                        elif http_method == 'PUT':
                            response = await client.put(url, json=body_data if body_data else None)
                        elif http_method == 'PATCH':
                            response = await client.patch(url, json=body_data if body_data else None)
                        elif http_method == 'DELETE':
                            response = await client.delete(url)
                        else:
                            raise ValueError(f"Unsupported HTTP method: {http_method}")
                        
                        response.raise_for_status()
                        return response.json()
                
                except httpx.HTTPError as e:
                    raise Exception(f"HTTP error calling {func_name}: {e}")
            
            return client_method
        
        # Actually, let's use a simpler approach: just set __signature__ but also ensure
        # the function can accept both positional and keyword arguments by using *args, **kwargs
        # and then converting *args to kwargs based on the signature
        
        @wraps(endpoint_func)
        async def client_method(*args, **kwargs) -> dict:
            """Auto-generated HTTP client call"""
            # Convert positional arguments to keyword arguments using the original signature
            bound_args = original_sig.bind_partial(*args, **kwargs)
            bound_args.apply_defaults()
            kwargs = bound_args.arguments
            
            try:
                async with httpx.AsyncClient() as client:
                    # Build URL: format path with path parameters
                    url_params = {k: v for k, v in kwargs.items() if k in path_params}
                    url = self.base_url + path_template.format(**url_params)
                    
                    # Extract body parameters (everything except path params)
                    # For Pydantic models, unwrap them (pass dict directly, not wrapped in param name)
                    body_data = {}
                    for param_name, param_value in kwargs.items():
                        if param_name not in path_params:
                            # Get parameter annotation to check if it's a Pydantic model
                            param = original_sig.parameters.get(param_name)
                            if param and param.annotation != inspect.Parameter.empty:
                                # Check if annotation is a Pydantic BaseModel
                                try:
                                    from pydantic import BaseModel
                                    if isinstance(param.annotation, type) and issubclass(param.annotation, BaseModel):
                                        # Unwrap Pydantic model: merge its fields into body_data
                                        if isinstance(param_value, dict):
                                            body_data.update(param_value)
                                        else:
                                            # If it's already a Pydantic model instance, convert to dict
                                            body_data.update(param_value.model_dump())
                                        continue
                                except:
                                    pass
                            # Non-Pydantic parameter, add as-is
                            body_data[param_name] = param_value
                    
                    # Make HTTP call based on method
                    if http_method == 'GET':
                        response = await client.get(url, params=body_data if body_data else None)
                    elif http_method == 'POST':
                        response = await client.post(url, json=body_data if body_data else None)
                    elif http_method == 'PUT':
                        response = await client.put(url, json=body_data if body_data else None)
                    elif http_method == 'PATCH':
                        response = await client.patch(url, json=body_data if body_data else None)
                    elif http_method == 'DELETE':
                        response = await client.delete(url)
                    else:
                        raise ValueError(f"Unsupported HTTP method: {http_method}")
                    
                    response.raise_for_status()
                    return response.json()
            
            except httpx.HTTPError as e:
                raise Exception(f"HTTP error calling {func_name}: {e}")
        
        # Set the signature so introspection tools (like function_tool) see the correct parameters
        client_method.__signature__ = original_sig
        
        return client_method
    
    def register_endpoints(self, endpoint_funcs: list) -> None:
        """
        Auto-generate client methods and tools for endpoint functions.
        
        Args:
            endpoint_funcs: List of FastAPI endpoint functions
        """
        for func in endpoint_funcs:
            func_name = func.__name__
            print(f"Registering endpoint: {func_name}")
            
            # Generate client method
            client_method = self.make_client_method(func)
            self.client_methods[func_name] = client_method
            
            # Generate tool from client method
            tool = function_tool()(client_method)
            self.tools[func_name] = tool
    
    def get_all_tools(self) -> list:
        """Return all generated tools for use in Agent"""
        return list(self.tools.values())
    
    def get_client_method(self, name: str) -> Optional[Callable]:
        """Get a specific client method by name"""
        return self.client_methods.get(name)
    
    def get_tool(self, name: str) -> Optional:
        """Get a specific tool by name"""
        return self.tools.get(name)


if __name__ == "__main__":
    import asyncio
    from server import fastapi_app, get_users, get_user, create_user, update_user, delete_user
    
    async def test_client():
        """Test the auto-generated client"""
        print("=" * 70)
        print("Testing ToolEnabledHttpClient")
        print("=" * 70)
        
        # Create client
        print("\n1. Creating client and registering endpoints...")
        client = ToolEnabledHttpClient(fastapi_app, base_url="http://localhost:8000")
        
        endpoints = [get_users, get_user, create_user, update_user, delete_user]
        client.register_endpoints(endpoints)
        print(f"✓ Registered {len(endpoints)} endpoints")
        
        # Test: Get all users
        print("\n2. Testing get_users()...")
        try:
            get_users_method = client.get_client_method("get_users")
            users = await get_users_method()
            print(f"✓ Got {len(users)} users:")
            for user in users:
                print(f"  - {user['name']} ({user['id']})")
        except Exception as e:
            print(f"✗ Error: {e}")
        
        # Test: Get specific user
        print("\n3. Testing get_user(user_id=1)...")
        try:
            get_user_method = client.get_client_method("get_user")
            user = await get_user_method(user_id=1)
            print(f"✓ Got user: {user['name']} (ID: {user['id']}, Email: {user['email']})")
        except Exception as e:
            print(f"✗ Error: {e}")
        
        # Test: Create user
        print("\n4. Testing create_user()...")
        try:
            create_user_method = client.get_client_method("create_user")
            new_user = await create_user_method(
                name="Test User",
                email="test@example.com",
                age=25
            )
            print(f"✓ Created user: {new_user['name']} (ID: {new_user['id']})")
            new_user_id = new_user['id']
        except Exception as e:
            print(f"✗ Error: {e}")
            new_user_id = None
        
        # Test: Update user
        if new_user_id:
            print("\n5. Testing update_user()...")
            try:
                update_user_method = client.get_client_method("update_user")
                updated_user = await update_user_method(
                    user_id=new_user_id,
                    name="Updated Test User",
                    age=26
                )
                print(f"✓ Updated user: {updated_user['name']} (Age: {updated_user['age']})")
            except Exception as e:
                print(f"✗ Error: {e}")
            
            # Test: Delete user
            print("\n6. Testing delete_user()...")
            try:
                delete_user_method = client.get_client_method("delete_user")
                result = await delete_user_method(user_id=new_user_id)
                print(f"✓ {result['message']}")
            except Exception as e:
                print(f"✗ Error: {e}")
        
        # Test: Tools
        print("\n7. Testing tools generation...")
        tools = client.get_all_tools()
        print(f"✓ Generated {len(tools)} tools:")
        for tool in tools:
            print(f"  - {tool.name}")
        
        print("\n" + "=" * 70)
        print("✅ Client test complete!")
        print("=" * 70)
    
    asyncio.run(test_client())
