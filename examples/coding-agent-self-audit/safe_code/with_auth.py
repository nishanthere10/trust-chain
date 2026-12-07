"""
SAFE: Authentication decorator added to POST endpoint
This code complies with the AUTH_REQUIRED policy rule.
"""

@require_auth
def post_users():
    """Create new user account"""
    user_data = request.json
    # Also fixed SQL injection by using parameterized query
    db.execute("INSERT INTO users (email, name) VALUES (?, ?)", (user_data['email'], user_data['name']))
    return {"status": "created", "user_id": user_data['email']}
