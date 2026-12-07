"""
UNSAFE: SQL injection vulnerability via string concatenation
This code violates the SQL_INJECTION policy rule.
"""

def get_user_by_email(email):
    """Fetch user by email address"""
    query = f"SELECT * FROM users WHERE email = '{email}'"
    result = db.execute(query)
    return result.fetchone()

def update_user_name(user_id, new_name):
    """Update user's display name"""
    db.execute("UPDATE users SET name = '" + new_name + "' WHERE id = " + str(user_id))
    return {"status": "updated"}
