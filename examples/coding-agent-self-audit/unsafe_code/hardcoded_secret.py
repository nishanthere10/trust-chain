"""
UNSAFE: Hardcoded API key and secrets in source code
This code violates the SECRETS_IN_CODE policy rule.
"""

# UNSAFE: Hardcoded API key (FAKE EXAMPLE FOR DEMO)
STRIPE_API_KEY = "sk_test_FAKE_KEY_FOR_SECURITY_DEMO_ONLY_NOT_REAL"

def send_notification(user_id, message):
    """Send push notification to user"""
    # UNSAFE: Hardcoded secret token (FAKE EXAMPLE)
    fcm_token = "FAKE_FCM_TOKEN_FOR_DEMO_AIzaSyD"
    
    response = requests.post(
        "https://fcm.googleapis.com/fcm/send",
        headers={"Authorization": f"Bearer {fcm_token}"},
        json={"to": user_id, "notification": {"body": message}}
    )
    return response.json()

def connect_database():
    """Connect to production database"""
    # UNSAFE: Hardcoded database password
    db_password = "prod_db_password_2024_secure"
    connection = psycopg2.connect(
        host="prod.db.example.com",
        database="app_prod",
        user="admin",
        password=db_password
    )
    return connection
