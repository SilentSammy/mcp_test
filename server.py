from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import csv
import os
from typing import List, Optional

# Create the FastAPI app
fastapi_app = FastAPI()

# CSV file path
CSV_FILE = "data/users.csv"

# Pydantic models
class User(BaseModel):
    id: int
    name: str
    email: str
    age: Optional[int] = None
    photo: Optional[str] = None  # filename from photos/ folder

class UserCreate(BaseModel):
    name: str
    email: str
    age: Optional[int] = None
    photo: Optional[str] = None

class UserUpdate(BaseModel):
    """Model for partial updates - all fields optional"""
    name: Optional[str] = None
    email: Optional[str] = None
    age: Optional[int] = None
    photo: Optional[str] = None

# Initialize CSV file if it doesn't exist
def init_csv():
    if not os.path.exists(CSV_FILE):
        with open(CSV_FILE, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['id', 'name', 'email', 'age', 'photo'])
            # Add some sample data
            writer.writerow([1, 'John Doe', 'john@example.com', 30, 'person1.jpg'])
            writer.writerow([2, 'Jane Smith', 'jane@example.com', 25, 'person2.jpg'])
            writer.writerow([3, 'Bob Johnson', 'bob@example.com', 35, 'person3.jpg'])

init_csv()

# Helper functions for CSV operations
def read_users() -> List[User]:
    users = []
    with open(CSV_FILE, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            users.append(User(
                id=int(row['id']),
                name=row['name'],
                email=row['email'],
                age=int(row['age']) if row['age'] else None,
                photo=row.get('photo') or None
            ))
    return users

def write_users(users: List[User]):
    with open(CSV_FILE, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['id', 'name', 'email', 'age', 'photo'])
        for user in users:
            writer.writerow([user.id, user.name, user.email, user.age or '', user.photo or ''])

def get_next_id() -> int:
    users = read_users()
    if not users:
        return 1
    return max(user.id for user in users) + 1

# API Endpoints
@fastapi_app.get("/")
def root():
    return {"message": "Welcome to the User Database API"}

@fastapi_app.get("/users", response_model=List[User])
def get_users():
    """Get all users from the database"""
    return read_users()

@fastapi_app.get("/users/{user_id}", response_model=User)
def get_user(user_id: int):
    """Get a specific user by ID"""
    users = read_users()
    for user in users:
        if user.id == user_id:
            return user
    raise HTTPException(status_code=404, detail="User not found")

@fastapi_app.post("/users", response_model=User)
def create_user(user: UserCreate):
    """Create a new user"""
    users = read_users()
    
    # Check if email already exists
    for existing_user in users:
        if existing_user.email == user.email:
            raise HTTPException(status_code=400, detail="Email already exists")
    
    new_user = User(
        id=get_next_id(),
        name=user.name,
        email=user.email,
        age=user.age,
        photo=user.photo
    )
    users.append(new_user)
    write_users(users)
    return new_user

@fastapi_app.put("/users/{user_id}", response_model=User)
def update_user(user_id: int, user_update: UserUpdate):
    """Update an existing user (partial updates supported)"""
    print(f"DEBUG: update_user called with user_id={user_id}, user_update={user_update}")
    print(f"DEBUG: user_update.age = {user_update.age}, type = {type(user_update.age)}")
    
    users = read_users()
    
    for i, user in enumerate(users):
        if user.id == user_id:
            # Merge: only update fields that are provided (not None)
            updated_user = User(
                id=user_id,
                name=user_update.name if user_update.name is not None else user.name,
                email=user_update.email if user_update.email is not None else user.email,
                age=user_update.age if user_update.age is not None else user.age,
                photo=user_update.photo if user_update.photo is not None else user.photo
            )
            print(f"DEBUG: Updated user={updated_user}")
            users[i] = updated_user
            write_users(users)
            return users[i]
    
    raise HTTPException(status_code=404, detail="User not found")

@fastapi_app.delete("/users/{user_id}")
def delete_user(user_id: int):
    """Delete a user"""
    users = read_users()
    
    for i, user in enumerate(users):
        if user.id == user_id:
            deleted_user = users.pop(i)
            write_users(users)
            return {"message": f"User {deleted_user.name} deleted successfully"}
    
    raise HTTPException(status_code=404, detail="User not found")

# Serve photos as static files
if os.path.exists("data/photos"):
    fastapi_app.mount("/photos", StaticFiles(directory="data/photos"), name="photos")

# Create MCP wrapper AFTER all endpoints are defined
from fastapi_mcp import FastApiMCP
app = FastApiMCP(fastapi_app)
app.mount_http()  # Mount MCP at default /mcp endpoint

if __name__ == "__main__":
    import uvicorn
    # Run the MCP-wrapped app
    uvicorn.run(fastapi_app, host="0.0.0.0", port=8000)
