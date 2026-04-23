#!/usr/bin/env python3
"""
Bootstrap LocalStack with all required AWS resources for local development.
Run after: docker compose -f docker-compose.localstack.yml up -d
"""
import boto3
import json
import time
import sys

ENDPOINT = "http://localhost:4566"
COGNITO_ENDPOINT = "http://localhost:9229"
REGION = "eu-west-1"

def client(service):
    endpoint = COGNITO_ENDPOINT if service == "cognito-idp" else ENDPOINT
    return boto3.client(
        service,
        endpoint_url=endpoint,
        region_name=REGION,
        aws_access_key_id="test",
        aws_secret_access_key="test",
    )


def create_sqs_queues():
    sqs = client("sqs")
    queues = [
        "socialplatform-dev-newsfeed-dlq",
        "socialplatform-dev-search-dlq",
        "socialplatform-dev-notification-dlq",
        "socialplatform-dev-analytics-dlq",
        "socialplatform-dev-erasure-dlq",
        "socialplatform-dev-newsfeed",
        "socialplatform-dev-search",
        "socialplatform-dev-notification",
        "socialplatform-dev-analytics",
        "socialplatform-dev-erasure",
    ]
    for q in queues:
        sqs.create_queue(QueueName=q, Attributes={"ReceiveMessageWaitTimeSeconds": "20"})
        print(f"  ✓ SQS queue: {q}")


def create_s3_buckets():
    s3 = client("s3")
    buckets = [
        "socialplatform-dev-media-000000000000",
        "socialplatform-dev-frontend-000000000000",
        "socialplatform-dev-admin-000000000000",
    ]
    for b in buckets:
        s3.create_bucket(
            Bucket=b,
            CreateBucketConfiguration={"LocationConstraint": REGION},
        )
        print(f"  ✓ S3 bucket: {b}")


def create_dynamodb_tables():
    ddb = client("dynamodb")

    tables = [
        {
            "TableName": "socialplatform-dev-likes",
            "AttributeDefinitions": [
                {"AttributeName": "post_id", "AttributeType": "S"},
                {"AttributeName": "user_id", "AttributeType": "S"},
            ],
            "KeySchema": [
                {"AttributeName": "post_id", "KeyType": "HASH"},
                {"AttributeName": "user_id", "KeyType": "RANGE"},
            ],
            "GlobalSecondaryIndexes": [
                {
                    "IndexName": "user-likes-index",
                    "KeySchema": [
                        {"AttributeName": "user_id", "KeyType": "HASH"},
                        {"AttributeName": "post_id", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                }
            ],
            "BillingMode": "PAY_PER_REQUEST",
        },
        {
            "TableName": "socialplatform-dev-newsfeed",
            "AttributeDefinitions": [
                {"AttributeName": "user_id", "AttributeType": "S"},
                {"AttributeName": "created_at", "AttributeType": "S"},
            ],
            "KeySchema": [
                {"AttributeName": "user_id", "KeyType": "HASH"},
                {"AttributeName": "created_at", "KeyType": "RANGE"},
            ],
            "BillingMode": "PAY_PER_REQUEST",
        },
        {
            "TableName": "socialplatform-dev-notifications",
            "AttributeDefinitions": [
                {"AttributeName": "user_id", "AttributeType": "S"},
                {"AttributeName": "created_at", "AttributeType": "S"},
            ],
            "KeySchema": [
                {"AttributeName": "user_id", "KeyType": "HASH"},
                {"AttributeName": "created_at", "KeyType": "RANGE"},
            ],
            "BillingMode": "PAY_PER_REQUEST",
        },
    ]

    for table in tables:
        ddb.create_table(**table)
        print(f"  ✓ DynamoDB table: {table['TableName']}")


def create_cognito():
    cognito = client("cognito-idp")
    pool = cognito.create_user_pool(
        PoolName="socialplatform-dev",
        UsernameAttributes=["email"],
        AutoVerifiedAttributes=["email"],
    )
    pool_id = pool["UserPool"]["Id"]

    app_client = cognito.create_user_pool_client(
        UserPoolId=pool_id,
        ClientName="socialplatform-dev-client",
        ExplicitAuthFlows=["ALLOW_USER_PASSWORD_AUTH", "ALLOW_REFRESH_TOKEN_AUTH"],
        GenerateSecret=False,
    )
    client_id = app_client["UserPoolClient"]["ClientId"]

    # Create admin group
    cognito.create_group(UserPoolId=pool_id, GroupName="admin")

    print(f"  ✓ Cognito User Pool: {pool_id}")
    print(f"  ✓ Cognito Client ID: {client_id}")

    # Update .env.local, replacing any existing COGNITO_* lines
    env_path = ".env.local"
    replacements = {
        "COGNITO_USER_POOL_ID": pool_id,
        "COGNITO_CLIENT_ID": client_id,
        "COGNITO_ENDPOINT_URL": COGNITO_ENDPOINT,
        "VITE_COGNITO_CLIENT_ID": client_id,
        "VITE_COGNITO_DOMAIN": COGNITO_ENDPOINT,
    }
    try:
        with open(env_path) as f:
            lines = f.readlines()
    except FileNotFoundError:
        lines = []

    written = set()
    new_lines = []
    for line in lines:
        key = line.split("=")[0].strip()
        if key in replacements:
            if key not in written:
                new_lines.append(f"{key}={replacements[key]}\n")
                written.add(key)
            # drop duplicate occurrences
        else:
            new_lines.append(line)

    for key, val in replacements.items():
        if key not in written:
            new_lines.append(f"{key}={val}\n")

    with open(env_path, "w") as f:
        f.writelines(new_lines)


def create_sns():
    sns = client("sns")
    topic = sns.create_topic(Name="socialplatform-dev-push-notifications")
    print(f"  ✓ SNS topic: {topic['TopicArn']}")


def main():
    print("Bootstrapping LocalStack resources...\n")

    print("SQS Queues:")
    create_sqs_queues()

    print("\nS3 Buckets:")
    create_s3_buckets()

    print("\nDynamoDB Tables:")
    create_dynamodb_tables()

    print("\nCognito:")
    create_cognito()

    print("\nSNS:")
    create_sns()

    print("\n✅ LocalStack bootstrap complete.")
    print("   .env.local updated with Cognito IDs.")


if __name__ == "__main__":
    main()
