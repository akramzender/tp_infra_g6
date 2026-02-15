# Projet G6 - Generateur "Profil → Image OCI + Deploiement Kubernetes + NetworkPolicies"

## Description

Ce projet est un generateur automatique qui prend en entree un fichier de profil (YAML) et produit :
- Une image Docker publiee sur Docker Hub
- Un deploiement Kubernetes via Helm (Deployment + Service)
- Des NetworkPolicies appliquant les regles reseau definies dans le profil

Le profil utilise dans ce projet est le profil **"Debug Ubuntu"** :
- OS : Ubuntu 22.04
- Logiciels : curl, jq, git
- Reseau : Default deny ingress/egress + exception TCP/80 ingress + exception UDP/53 egress (DNS)

---

## Prerequis

Avant de commencer, assurez-vous d'avoir installe les outils suivants :

| Outil | Version recommandee | Lien |
|---|---|---|
| Docker Desktop | 24.x ou plus | https://www.docker.com/products/docker-desktop |
| kubectl | 1.28 ou plus | https://kubernetes.io/docs/tasks/tools/ |
| Minikube | 1.30 ou plus | https://minikube.sigs.k8s.io/docs/start/ |
| Helm | 3.x | https://helm.sh/docs/intro/install/ |
| Git | 2.x | https://git-scm.com/ |
| Python | 3.8 ou plus | https://www.python.org/ |

Installez egalement la dependance Python :
```bash
pip install pyyaml
```

---

## Structure du projet

```
projet-g6/
├── profile.yaml                        # Fichier de profil d'entree
├── generate.py                         # Script generateur principal
├── generated/
│   ├── Dockerfile                      # Genere automatiquement
│   └── helm/
│       ├── Chart.yaml                  # Metadonnees du chart Helm
│       ├── values.yaml                 # Valeurs configurables
│       └── templates/
│           ├── namespace.yaml          # Namespace dedie
│           ├── deployment.yaml         # Deploiement Kubernetes
│           ├── service.yaml            # Service ClusterIP
│           └── networkpolicy.yaml      # Politiques reseau
└── README.md                           # Documentation
```

---

## Fichier de profil (profile.yaml)

Le fichier `profile.yaml` est l'entree du generateur. Il decrit :
- L'OS et sa version
- Les logiciels a installer dans l'image
- Les regles reseau L3/L4

```yaml
profile:
  name: debug-ubuntu
  version: "1.0"

os:
  distro: ubuntu
  version: "22.04"

packages:
  - curl
  - jq
  - git

network:
  default_deny_ingress: true
  default_deny_egress: true
  rules:
    - direction: ingress
      protocol: TCP
      port: 80
      from:
        namespace: ingress-nginx
    - direction: egress
      protocol: UDP
      port: 53
      to:
        namespace: kube-system
```

---

## Etape 1 - Generer les fichiers

Lancez le script generateur en pointant vers votre fichier de profil :

```bash
python generate.py profile.yaml
```

Le script va automatiquement generer :
- `generated/Dockerfile` : image Ubuntu avec curl, jq et git
- `generated/helm/Chart.yaml` : metadonnees du chart
- `generated/helm/values.yaml` : valeurs du deploiement
- `generated/helm/templates/deployment.yaml` : deploiement Kubernetes
- `generated/helm/templates/service.yaml` : service ClusterIP sur le port 80
- `generated/helm/templates/networkpolicy.yaml` : politiques reseau

---

## Etape 2 - Construire et publier l'image Docker

### 2.1 Connectez-vous a Docker Hub

```bash
docker login
```

### 2.2 Construire l'image

```bash
docker build -t akramzender/debug-ubuntu:ubuntu-debug-ubuntu-v1.0 -f generated/Dockerfile .
```

Le tag encode :
- `ubuntu` : l'OS utilise
- `debug-ubuntu` : l'identifiant du profil
- `v1.0` : la version du profil

### 2.3 Pousser l'image sur Docker Hub

```bash
docker push akramzender/debug-ubuntu:ubuntu-debug-ubuntu-v1.0
```

L'image est maintenant disponible publiquement sur :
```
https://hub.docker.com/r/akramzender/debug-ubuntu
```

---

## Etape 3 - Deployer sur Kubernetes avec Helm

### 3.1 Demarrer Minikube

```bash
minikube start --driver=docker
```

### 3.2 Verifier que le cluster est pret

```bash
kubectl get nodes
```

Vous devez voir le noeud `minikube` avec le statut `Ready`.

### 3.3 Deployer avec Helm (commande unique)

```bash
helm install debug-ubuntu generated/helm --namespace debug-ubuntu --create-namespace
```

### 3.4 Verifier le deploiement

```bash
# Voir tous les ressources deployees
kubectl get all -n debug-ubuntu

# Verifier les NetworkPolicies
kubectl get networkpolicy -n debug-ubuntu

# Voir les details du deploiement
kubectl describe deployment debug-ubuntu -n debug-ubuntu
```

---

## Etape 4 - Mettre a jour le deploiement

Si vous modifiez le profil ou les templates, mettez a jour le deploiement avec :

```bash
helm upgrade debug-ubuntu generated/helm --namespace debug-ubuntu
```

---

## Regles reseau appliquees

Les NetworkPolicies generees appliquent les regles suivantes :

| Politique | Direction | Protocole | Port | Description |
|---|---|---|---|---|
| default-deny | Ingress + Egress | - | - | Bloque tout le trafic par defaut |
| debug-ubuntu-allow | Ingress | TCP | 80 | Autorise le trafic depuis l'Ingress controller |
| debug-ubuntu-allow | Egress | UDP | 53 | Autorise les requetes DNS vers kube-system |

---

## Image Docker publiee

| Champ | Valeur |
|---|---|
| Registry | Docker Hub |
| Repository | akramzender/debug-ubuntu |
| Tag | ubuntu-debug-ubuntu-v1.0 |
| OS de base | Ubuntu 22.04 |
| Logiciels inclus | curl, jq, git |

---

## Desinstaller le deploiement

Pour supprimer completement le deploiement :

```bash
helm uninstall debug-ubuntu --namespace debug-ubuntu
kubectl delete namespace debug-ubuntu
```

---

## Auteurs

Projet realise dans le cadre du cours d'infrastructure - Groupe 6
