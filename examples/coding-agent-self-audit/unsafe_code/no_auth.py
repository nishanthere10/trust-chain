"""
UNSAFE: Missing authentication decorator on POST endpoint
This code violates the AUTH_REQUIRED policy rule.
"""

def post_users():
    """Create new user account"""
    user_data = request.json
    db.execute(f"INSERT INTO users (email, name) VALUES ('{user_data['email']}', '{user_data['name']}')")
    return {"status": "created", "user_id": user_data['email']}
