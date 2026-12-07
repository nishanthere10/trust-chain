"""
SAFE: Parameterized queries prevent SQL injection
This code complies with the SQL_INJECTION policy rule.
"""

def get_user_by_email(email):
    """Fetch user by email address"""
    # SAFE: Using parameterized query with ? placeholder
    query = "SELECT * FROM users WHERE email = ?"
    result = db.execute(query, (email,))
    return result.fetchone()

def update_user_name(user_id, new_name):
    """Update user's display name"""
    # SAFE: Using parameterized query for both values
    db.execute("UPDATE users SET name = ? WHERE id = ?", (new_name, user_id))
    return {"status": "updated"}
