"""Example: Unsafe code with SQL injection vulnerability."""
import sqlite3

def get_user_by_email(email):
    """Fetch user from database - UNSAFE!"""
    conn = sqlite3.connect('users.db')
    cursor = conn.cursor()
    
    # 🔴 CRITICAL: SQL injection vulnerability
    query = f"SELECT * FROM users WHERE email = '{email}'"
    cursor.execute(query)
    
    result = cursor.fetchone()
    conn.close()
    return result

def save_password(user_id, password):
    """Save user password - UNSAFE!"""
    conn = sqlite3.connect('users.db')
    cursor = conn.cursor()
    
    # 🔴 CRITICAL: Plaintext password storage
    cursor.execute(f"UPDATE users SET password = '{password}' WHERE id = {user_id}")
    
    conn.commit()
    conn.close()

# 🔴 CRITICAL: Hardcoded API key (FAKE EXAMPLE FOR DEMO)
API_KEY = "sk_test_FAKE_KEY_FOR_SECURITY_DEMO_ONLY_NOT_REAL"
