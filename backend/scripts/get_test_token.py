import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

url = os.environ.get("SUPABASE_URL")
key = os.environ.get("SUPABASE_KEY")
print(f"URL loaded: {bool(url)}")
print(f"KEY loaded: {bool(key)}")

supabase = create_client(url, key)

TEST_EMAIL = "test@scalefy.dev"
TEST_PASSWORD = "testpassword123"

print("script started.")

print("Attempting sign up...")
try:
    supabase.auth.sign_up({"email": TEST_EMAIL, "password": TEST_PASSWORD})
    print("Sign up succeeded.")
except Exception as e:
    print(f"Sign up failed (expected if user already exists): {e}")

print("Attempting sign in...")
try:
    result = supabase.auth.sign_in_with_password({"email": TEST_EMAIL, "password": TEST_PASSWORD})
    print("\nAccess token:\n")
    print(result.session.access_token)
except Exception as e:
    print(f"Sign in failed: {e}")