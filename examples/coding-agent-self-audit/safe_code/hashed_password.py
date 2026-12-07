"""
SAFE: Passwords properly hashed before storage using bcrypt
This code complies with the PASSWORD_PLAINTEXT policy rule.
"""
import bcrypt

def register_user():
    """Register a new user with email and password"""
    email = request.json.get('email')
    password = request.json.get('password')
    
    # SAFE: Hash password before storing
    hashed = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
    
    user = User(email=email, password_hash=hashed.decode('utf-8'))
    db.session.add(user)
    db.session.commit()
    
    return {"status": "registered", "email": email}

def change_password(user_id):
    """Update user password"""
    user = User.query.get(user_id)
    new_password = request.json.get('password')
    
    # SAFE: Hash new password before assignment
    user.password_hash = bcrypt.hashpw(new_password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    db.session.commit()
    
    return {"status": "password_changed"}
