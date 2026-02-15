import yaml
import os
import sys

# ─────────────────────────────────────────────
# 1. LECTURE DU PROFIL
# ─────────────────────────────────────────────

def load_profile(path="profile.yaml"):
    with open(path, "r") as f:
        return yaml.safe_load(f)

# ─────────────────────────────────────────────
# 2. GENERATION DU DOCKERFILE
# ─────────────────────────────────────────────

def generate_dockerfile(profile):
    distro  = profile["os"]["distro"]
    version = profile["os"]["version"]
    packages = profile["packages"]

    base_image = f"{distro}:{version}"
    pkg_list   = " ".join(packages)

    dockerfile = f"""FROM {base_image}

RUN apt-get update && \\
    apt-get install -y {pkg_list} && \\
    rm -rf /var/lib/apt/lists/*

CMD ["bash"]
"""
    os.makedirs("generated", exist_ok=True)
    with open("generated/Dockerfile", "w") as f:
        f.write(dockerfile)
    print("[OK] Dockerfile généré → generated/Dockerfile")

# ─────────────────────────────────────────────
# 3. GENERATION DU CHART HELM
# ─────────────────────────────────────────────

def generate_helm(profile):
    name      = profile["profile"]["name"]
    distro    = profile["os"]["distro"]
    version   = profile["os"]["version"]
    prof_ver  = profile["profile"]["version"]

    # Tag de l'image : ex ubuntu-debug-ubuntu-v1.0
    image_tag = f"{distro}-{name}-v{prof_ver}"

    # Dossiers du chart
    os.makedirs("generated/helm/templates", exist_ok=True)

    # ── Chart.yaml ──────────────────────────────
    chart_yaml = f"""apiVersion: v2
name: {name}
description: Chart généré automatiquement pour le profil {name}
type: application
version: {prof_ver}
appVersion: "{prof_ver}"
"""
    with open("generated/helm/Chart.yaml", "w") as f:
        f.write(chart_yaml)
    print("[OK] Chart.yaml généré")

    # ── values.yaml ─────────────────────────────
    # Remplace TON_DOCKERHUB_USERNAME par ton vrai username Docker Hub
    values_yaml = f"""replicaCount: 1

image:
  repository: TON_DOCKERHUB_USERNAME/{name}
  tag: "{image_tag}"
  pullPolicy: IfNotPresent

namespace: {name}

service:
  type: ClusterIP
  port: 80

app:
  name: {name}
"""
    with open("generated/helm/values.yaml", "w") as f:
        f.write(values_yaml)
    print("[OK] values.yaml généré")

    # ── templates/deployment.yaml ────────────────
    deployment_yaml = """apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ .Values.app.name }}
  namespace: {{ .Values.namespace }}
  labels:
    app: {{ .Values.app.name }}
spec:
  replicas: {{ .Values.replicaCount }}
  selector:
    matchLabels:
      app: {{ .Values.app.name }}
  template:
    metadata:
      labels:
        app: {{ .Values.app.name }}
    spec:
      containers:
        - name: {{ .Values.app.name }}
          image: "{{ .Values.image.repository }}:{{ .Values.image.tag }}"
          imagePullPolicy: {{ .Values.image.pullPolicy }}
          ports:
            - containerPort: 80
"""
    with open("generated/helm/templates/deployment.yaml", "w") as f:
        f.write(deployment_yaml)
    print("[OK] deployment.yaml généré")

    # ── templates/service.yaml ───────────────────
    service_yaml = """apiVersion: v1
kind: Service
metadata:
  name: {{ .Values.app.name }}-svc
  namespace: {{ .Values.namespace }}
spec:
  selector:
    app: {{ .Values.app.name }}
  ports:
    - protocol: TCP
      port: {{ .Values.service.port }}
      targetPort: 80
  type: {{ .Values.service.type }}
"""
    with open("generated/helm/templates/service.yaml", "w") as f:
        f.write(service_yaml)
    print("[OK] service.yaml généré")

    # ── templates/networkpolicy.yaml ─────────────
    generate_network_policies(profile, name)

    # ── templates/namespace.yaml ─────────────────
    namespace_yaml = f"""apiVersion: v1
kind: Namespace
metadata:
  name: {name}
"""
    with open("generated/helm/templates/namespace.yaml", "w") as f:
        f.write(namespace_yaml)
    print("[OK] namespace.yaml généré")


# ─────────────────────────────────────────────
# 4. GENERATION DES NETWORKPOLICIES
# ─────────────────────────────────────────────

def generate_network_policies(profile, name):
    network = profile["network"]
    rules   = network.get("rules", [])

    ingress_rules = [r for r in rules if r["direction"] == "ingress"]
    egress_rules  = [r for r in rules if r["direction"] == "egress"]

    # Construit les blocs ingress
    ingress_block = ""
    if ingress_rules:
        ingress_block = "  ingress:\n"
        for rule in ingress_rules:
            ns = rule.get("from", {}).get("namespace", "")
            ingress_block += f"""  - from:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: {ns}
    ports:
    - protocol: {rule["protocol"]}
      port: {rule["port"]}
"""
    else:
        ingress_block = "  ingress: []\n"

    # Construit les blocs egress
    egress_block = ""
    if egress_rules:
        egress_block = "  egress:\n"
        for rule in egress_rules:
            ns = rule.get("to", {}).get("namespace", "")
            egress_block += f"""  - to:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: {ns}
    ports:
    - protocol: {rule["protocol"]}
      port: {rule["port"]}
"""
    else:
        egress_block = "  egress: []\n"

    # Détermine les policyTypes
    policy_types = []
    if network.get("default_deny_ingress"):
        policy_types.append("Ingress")
    if network.get("default_deny_egress"):
        policy_types.append("Egress")
    policy_types_str = "\n".join([f"  - {pt}" for pt in policy_types])

    networkpolicy_yaml = f"""# Policy 1 : Default Deny (tout bloquer)
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: {{{{ .Values.namespace }}}}
spec:
  podSelector: {{}}
  policyTypes:
{policy_types_str}
---
# Policy 2 : Exceptions autorisées
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: {{{{ .Values.app.name }}}}-allow
  namespace: {{{{ .Values.namespace }}}}
spec:
  podSelector:
    matchLabels:
      app: {{{{ .Values.app.name }}}}
  policyTypes:
{policy_types_str}
{ingress_block}{egress_block}"""

    with open("generated/helm/templates/networkpolicy.yaml", "w") as f:
        f.write(networkpolicy_yaml)
    print("[OK] networkpolicy.yaml généré")


# ─────────────────────────────────────────────
# 5. MAIN
# ─────────────────────────────────────────────

if __name__ == "__main__":
    profile_path = sys.argv[1] if len(sys.argv) > 1 else "profile.yaml"
    print(f"\n Lecture du profil : {profile_path}\n")

    profile = load_profile(profile_path)

    generate_dockerfile(profile)
    generate_helm(profile)

    print("\n Tous les fichiers ont été générés dans le dossier generated/")
    print(" Prochaine étape : docker build + docker push + helm install\n")