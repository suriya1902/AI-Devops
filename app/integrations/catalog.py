PROVIDER_CATALOG = [
    {
        "provider": "kubernetes",
        "resources": ["nodes", "pods", "deployments"],
        "authentication": "Kubernetes bearer token",
        "mode": "read_only",
        "configured": False,
    },
    {
        "provider": "docker_swarm",
        "resources": ["nodes", "services", "tasks"],
        "authentication": "Protected Docker API proxy",
        "mode": "read_only",
        "configured": False,
    },
    {
        "provider": "aws",
        "resources": ["EC2 instances", "RDS instances"],
        "authentication": "Pre-authenticated boto3 clients",
        "mode": "read_only",
        "configured": False,
    },
    {
        "provider": "azure",
        "resources": ["Virtual machines", "AKS clusters"],
        "authentication": "Pre-authenticated Azure SDK clients",
        "mode": "read_only",
        "configured": False,
    },
]
