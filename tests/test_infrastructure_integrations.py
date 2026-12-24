from types import SimpleNamespace

import httpx
import pytest

from app.integrations.aws import collect_aws_inventory
from app.integrations.azure import collect_azure_inventory
from app.integrations.catalog import PROVIDER_CATALOG
from app.integrations.docker_swarm import collect_swarm_inventory
from app.integrations.kubernetes import collect_kubernetes_inventory
from app.main import app
from app.schemas.telemetry import InfrastructureInventory


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class FakeHttp:
    def __init__(self, routes):
        self.routes = routes
        self.calls = []

    def get(self, url, headers, timeout):
        self.calls.append((url, headers, timeout))
        path = url.split("example.test", 1)[1]
        return FakeResponse(self.routes[path])


def test_kubernetes_inventory_normalizes_nodes_pods_and_deployments():
    http = FakeHttp({
        "/api/v1/nodes": {"items": [{
            "metadata": {"name": "worker-1", "uid": "node-1"},
            "status": {"conditions": [{"type": "Ready", "status": "True"}],
                       "nodeInfo": {"kubeletVersion": "v1.30.0"}},
        }]},
        "/api/v1/namespaces/default/pods": {"items": [{
            "metadata": {"name": "api-abc", "uid": "pod-1", "namespace": "default"},
            "status": {"phase": "Running"}, "spec": {"nodeName": "worker-1"},
        }]},
        "/apis/apps/v1/namespaces/default/deployments": {"items": [{
            "metadata": {"name": "api", "uid": "deploy-1"},
            "spec": {"replicas": 2}, "status": {"readyReplicas": 1},
        }]},
    })
    items = collect_kubernetes_inventory("https://example.test", "token", client=http)
    assert [item.resource_type for item in items] == ["node", "pod", "deployment"]
    assert items[0].state == "ready"
    assert items[2].state == "degraded"
    assert all(call[1]["Authorization"] == "Bearer token" for call in http.calls)


def test_kubernetes_rejects_invalid_namespace_and_endpoint():
    with pytest.raises(ValueError):
        collect_kubernetes_inventory("https://example.test", "token", "default/secret")
    with pytest.raises(ValueError):
        collect_kubernetes_inventory("http://user:pass@example.test", "token")


def test_docker_swarm_inventory_normalizes_services():
    http = FakeHttp({
        "/nodes": [{"ID": "n1", "Spec": {"Name": "manager", "Role": "manager"},
                    "Status": {"State": "ready"}}],
        "/services": [{"ID": "s1", "Spec": {"Name": "api", "Mode": {
            "Replicated": {"Replicas": 2}}}, "ServiceStatus": {"RunningTasks": 2}}],
        "/tasks": [{"ID": "t1", "Name": "api.1", "ServiceID": "s1",
                    "Status": {"State": "running"}}],
    })
    items = collect_swarm_inventory("https://example.test", client=http)
    assert [item.resource_type for item in items] == ["node", "service", "task"]
    assert items[1].state == "healthy"


def test_aws_inventory_uses_read_only_describe_calls():
    class Paginator:
        def paginate(self):
            return [{"Reservations": [{"Instances": [{
                "InstanceId": "i-123", "InstanceType": "t3.micro",
                "State": {"Name": "running"}, "Tags": [{"Key": "Name", "Value": "demo"}],
            }]}]}]

    class EC2:
        def get_paginator(self, operation):
            assert operation == "describe_instances"
            return Paginator()

    class RDS:
        def describe_db_instances(self):
            return {"DBInstances": [{
                "DBInstanceIdentifier": "db-demo", "DBInstanceStatus": "available",
                "Engine": "postgres", "EngineVersion": "16",
            }]}

    items = collect_aws_inventory(EC2(), RDS(), "ap-south-1")
    assert [item.resource_type for item in items] == ["ec2_instance", "rds_instance"]
    assert items[0].name == "demo"
    assert items[1].state == "available"


def test_azure_inventory_normalizes_vm_and_aks():
    vm = SimpleNamespace(
        id="/subscriptions/s/resourceGroups/g/providers/Microsoft.Compute/virtualMachines/vm1",
        name="vm1", location="centralindia",
        instance_view=SimpleNamespace(statuses=[SimpleNamespace(code="PowerState/running")]),
        hardware_profile=SimpleNamespace(vm_size="Standard_B2s"),
    )
    cluster = SimpleNamespace(
        id="/subscriptions/s/resourceGroups/g/providers/Microsoft.ContainerService/managedClusters/aks1",
        name="aks1", location="centralindia", provisioning_state="Succeeded",
        kubernetes_version="1.30",
    )
    compute = SimpleNamespace(virtual_machines=SimpleNamespace(list_all=lambda: [vm]))
    containers = SimpleNamespace(managed_clusters=SimpleNamespace(list=lambda: [cluster]))
    items = collect_azure_inventory(compute, containers)
    assert [item.resource_type for item in items] == ["virtual_machine", "aks_cluster"]
    assert items[0].state == "running"
    assert items[1].state == "succeeded"


def test_inventory_schema_is_provider_neutral():
    item = collect_aws_inventory(
        SimpleNamespace(get_paginator=lambda _: SimpleNamespace(paginate=lambda: [])),
        SimpleNamespace(describe_db_instances=lambda: {"DBInstances": []}),
        "ap-south-1",
    )
    inventory = InfrastructureInventory(
        provider="aws", resources=item, count=len(item), observed_at=__import__("datetime").datetime.now()
    )
    assert inventory.count == 0
    assert {entry["provider"] for entry in PROVIDER_CATALOG} == {
        "kubernetes", "docker_swarm", "aws", "azure"
    }


def test_http_adapter_propagates_upstream_failure():
    class BrokenHttp:
        def get(self, *args, **kwargs):
            raise httpx.ConnectError("offline")

    with pytest.raises(httpx.ConnectError):
        collect_swarm_inventory("https://example.test", client=BrokenHttp())



def test_provider_catalog_requires_authentication(client):
    response = client.get("/integrations/providers")
    assert response.status_code == 200
    providers = response.json()["providers"]
    assert {item["provider"] for item in providers} == {
        "kubernetes", "docker_swarm", "aws", "azure"
    }
    assert all(item["mode"] == "read_only" for item in providers)


def test_provider_catalog_rejects_unauthenticated_request(client):
    client.headers.pop("Authorization")
    assert client.get("/integrations/providers").status_code == 401
