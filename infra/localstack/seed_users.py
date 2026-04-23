#!/usr/bin/env python3
"""
Seed test users for local development.
Run after: docker-compose -f docker-compose.localstack.yml up -d
           python infra/localstack/bootstrap.py
"""
import sys
import time
import boto3
import requests
from botocore.exceptions import ClientError

AUTH_URL = "http://localhost:8001"
COGNITO_ENDPOINT = "http://localhost:9229"
REGION = "eu-west-1"

TEST_USER = {
    "email": "user@example.com",
    "username": "testuser",
    "password": "Test1234!",
    "given_name": "Test",
    "family_name": "User",
}
TEST_ADMIN = {
    "email": "admin@example.com",
    "username": "testadmin",
    "password": "Admin1234!",
    "given_name": "Test",
    "family_name": "Admin",
}


def cognito():
    return boto3.client(
        "cognito-idp",
        endpoint_url=COGNITO_ENDPOINT,
        region_name=REGION,
        aws_access_key_id="test",
        aws_secret_access_key="test",
    )


def wait_for_auth():
    print("Waiting for auth service at http://localhost:8001 ...")
    for _ in range(30):
        try:
            if requests.get(f"{AUTH_URL}/health", timeout=3).status_code == 200:
                print("  ✓ Auth service ready\n")
                return
        except Exception:
            pass
        time.sleep(2)
    print("  ✗ Auth service did not become ready. Is docker-compose up and running?")
    sys.exit(1)


def get_pool_id():
    pools = cognito().list_user_pools(MaxResults=10)["UserPools"]
    if not pools:
        print("  ✗ No Cognito user pools found. Run bootstrap.py first.")
        sys.exit(1)
    return pools[0]["Id"]


def register(user: dict):
    r = requests.post(
        f"{AUTH_URL}/api/v1/auth/register",
        json=user,
        timeout=10,
    )
    if r.status_code == 409:
        print(f"  ~ {user['email']} already registered, skipping")
        return
    r.raise_for_status()
    print(f"  ✓ Registered: {user['email']}")


def confirm(pool_id: str, email: str):
    try:
        cognito().admin_confirm_sign_up(UserPoolId=pool_id, Username=email)
        print(f"  ✓ Confirmed: {email}")
    except ClientError as e:
        code = e.response["Error"]["Code"]
        if code in ("NotAuthorizedException", "InvalidParameterException"):
            # already confirmed
            print(f"  ~ Already confirmed: {email}")
        else:
            raise


def add_to_group(pool_id: str, email: str, group: str):
    try:
        cognito().admin_add_user_to_group(
            UserPoolId=pool_id, Username=email, GroupName=group
        )
        print(f"  ✓ Added {email} to group '{group}'")
    except ClientError as e:
        print(f"  ~ add_to_group: {e.response['Error']['Code']}")


def verify_login(user: dict) -> bool:
    try:
        r = requests.post(
            f"{AUTH_URL}/api/v1/auth/login",
            json={"email": user["email"], "password": user["password"]},
            timeout=10,
        )
        r.raise_for_status()
        token = r.json()["access_token"]
        print(f"  ✓ Login OK: {user['email']}  (token: {token[:24]}…)")
        return True
    except Exception as e:
        print(f"  ✗ Login failed for {user['email']}: {e}")
        return False


def main():
    print("=" * 52)
    print("  SocialPlatform — seed test users")
    print("=" * 52 + "\n")

    wait_for_auth()
    pool_id = get_pool_id()
    print(f"Pool: {pool_id}\n")

    print("Registering:")
    register(TEST_USER)
    register(TEST_ADMIN)

    print("\nConfirming:")
    confirm(pool_id, TEST_USER["email"])
    confirm(pool_id, TEST_ADMIN["email"])

    print("\nGroups:")
    add_to_group(pool_id, TEST_ADMIN["email"], "admin")

    print("\nVerifying logins:")
    ok_user = verify_login(TEST_USER)
    ok_admin = verify_login(TEST_ADMIN)

    print("\n" + "=" * 52)
    if ok_user and ok_admin:
        print("✅ Seed complete.\n")
    else:
        print("⚠️  Seed finished with login errors (see above).\n")

    print("  Test user  → http://localhost:5173")
    print(f"    email:    {TEST_USER['email']}")
    print(f"    password: {TEST_USER['password']}\n")
    print("  Admin panel → http://localhost:5174")
    print(f"    email:    {TEST_ADMIN['email']}")
    print(f"    password: {TEST_ADMIN['password']}")
    print("=" * 52)


if __name__ == "__main__":
    main()
