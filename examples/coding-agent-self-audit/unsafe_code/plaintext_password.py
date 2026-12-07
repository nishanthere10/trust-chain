"""
UNSAFE: Password stored in plaintext without hashing
This code violates the PASSWORD_PLAINTEXT policy rule.
"""

def register_user():
    """Register a new user with email and password"""
    email = request.json.get('email')
    password = request.json.get('password')
    
    # UNSAFE: Storing password in plaintext
    user = User(email=email, password=password)
    db.session.add(user)
    db.session.commit()
    
    return {"status": "registered", "email": email}

def change_password(user_id):
    """Update user password"""
    user = User.query.get(user_id)
    new_password = request.json.get('password')
    
    # UNSAFE: No hashing before assignment
    user.password = new_password
    db.session.commit()
    
    return {"status": "password_changed"}
