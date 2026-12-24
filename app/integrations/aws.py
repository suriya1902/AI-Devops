from typing import Any

from app.integrations.common import resource
from app.schemas.telemetry import InfrastructureResource


def collect_aws_inventory(
    ec2_client: Any, rds_client: Any, region: str
) -> list[InfrastructureResource]:
    """Normalize EC2 and RDS inventory from already-authenticated boto3 clients."""
    results: list[InfrastructureResource] = []
    paginator = ec2_client.get_paginator("describe_instances")
    for page in paginator.paginate():
        for reservation in page.get("Reservations", []):
            for instance in reservation.get("Instances", []):
                tags = {tag["Key"]: tag["Value"] for tag in instance.get("Tags", [])}
                results.append(
                    resource(
                        "aws", "ec2_instance", instance["InstanceId"],
                        tags.get("Name", instance["InstanceId"]),
                        instance.get("State", {}).get("Name", "unknown"),
                        region=region,
                        metadata={"instance_type": instance.get("InstanceType")},
                    )
                )
    for db in rds_client.describe_db_instances().get("DBInstances", []):
        results.append(
            resource(
                "aws", "rds_instance", db["DBInstanceIdentifier"],
                db["DBInstanceIdentifier"], db.get("DBInstanceStatus", "unknown"),
                region=region,
                metadata={
                    "engine": db.get("Engine"),
                    "engine_version": db.get("EngineVersion"),
                    "multi_az": db.get("MultiAZ", False),
                },
            )
        )
    return results
