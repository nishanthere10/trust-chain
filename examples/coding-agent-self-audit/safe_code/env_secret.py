"""
SAFE: Secrets loaded from environment variables instead of hardcoded
This code complies with the SECRETS_IN_CODE policy rule.
"""
import os

# SAFE: Load API key from environment
STRIPE_API_KEY = os.environ.get("STRIPE_API_KEY")

def send_notification(user_id, message):
    """Send push notification to user"""
    # SAFE: Load FCM token from environment
    fcm_token = os.environ.get("FCM_SERVER_TOKEN")
    
    if not fcm_token:
        raise ValueError("FCM_SERVER_TOKEN environment variable not set")
    
    response = requests.post(
        "https://fcm.googleapis.com/fcm/send",
        headers={"Authorization": f"Bearer {fcm_token}"},
        json={"to": user_id, "notification": {"body": message}}
    )
    return response.json()

def connect_database():
    """Connect to production database"""
    # SAFE: Load database password from environment
    db_password = os.environ.get("DATABASE_PASSWORD")
    db_host = os.environ.get("DATABASE_HOST", "localhost")
    
    if not db_password:
        raise ValueError("DATABASE_PASSWORD environment variable not set")
    
    connection = psycopg2.connect(
        host=db_host,
        database="app_prod",
        user="admin",
        password=db_password
    )
    return connection
