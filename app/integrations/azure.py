from typing import Any

from app.integrations.common import resource
from app.schemas.telemetry import InfrastructureResource


def collect_azure_inventory(
    compute_client: Any,
    containers_client: Any,
    resource_group: str | None = None,
) -> list[InfrastructureResource]:
    """Normalize Azure VM and AKS inventory from authenticated Azure SDK clients."""
    results: list[InfrastructureResource] = []
    vms = (
        compute_client.virtual_machines.list(resource_group)
        if resource_group
        else compute_client.virtual_machines.list_all()
    )
    for vm in vms:
        instance_view = getattr(vm, "instance_view", None)
        statuses = getattr(instance_view, "statuses", None) or []
        power_state = next(
            (
                item.code.split("/", 1)[-1]
                for item in statuses
                if item.code.startswith("PowerState/")
            ),
            "unknown",
        )
        results.append(
            resource(
                "azure", "virtual_machine", vm.id, vm.name, power_state,
                region=getattr(vm, "location", None),
                metadata={
                    "vm_size": getattr(
                        getattr(vm, "hardware_profile", None), "vm_size", None
                    )
                },
            )
        )
    clusters = (
        containers_client.managed_clusters.list_by_resource_group(resource_group)
        if resource_group
        else containers_client.managed_clusters.list()
    )
    for cluster in clusters:
        results.append(
            resource(
                "azure", "aks_cluster", cluster.id, cluster.name,
                getattr(
                    cluster.provisioning_state, "value", cluster.provisioning_state
                ) or "unknown",
                region=getattr(cluster, "location", None),
                metadata={"kubernetes_version": getattr(cluster, "kubernetes_version", None)},
            )
        )
    return results
