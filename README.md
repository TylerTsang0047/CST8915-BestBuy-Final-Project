# CST8915-BestBuy-Final-Project

## Student Information

- **Name:** Tyler Tsang
- **Student ID:** 041297555
- **Course:** CST8915 - Full-Stack Native Cloud Development


## Architecture Diagram

```mermaid
flowchart TD
    C[Customer] --> WEB
    E[Employee] --> WEB

    subgraph Runtime[Target AKS / Local Docker Fallback]
        WEB[Store Web]
        OS[Order Service]
        FS[Fulfillment Service]

        WEB --> OS
        WEB --> FS
    end

    OS --> SB[Azure Service Bus]
    OS --> DB[Azure Cosmos DB]

    SB --> FS
    FS --> DB

    OS --> BL[Azure Blob Storage]
    BL --> SY[Azure Synapse Analytics]
    SY --> M[Store Manager]

    GH[GitHub Actions] --> DH[Docker Hub]
    DH -. Intended deployment .-> Runtime
```

The Order Service stores customer orders in Cosmos DB and publishes
messages to Azure Service Bus. The Fulfillment Service consumes these
messages and updates the order status from pending to processing.
Employees can then mark orders as fulfilled.

Order data is exported to Azure Blob Storage and analyzed using
Azure Synapse Analytics.

## 3. Application Components and CI/CD

| Component | Source Code | Docker Hub Image | 
|---|---|---|---|
| Store Web | [Source](./store-web) | [Image](https://hub.docker.com/repository/docker/tylertsang442/bestbuy-store-web/general) | [Run](https://github.com/TylerTsang0047/CST8915-BestBuy-Final-Project/actions/runs/49062685297/job/150917746402K) |
| Order Service | [Source](./order-service) | [Image](https://hub.docker.com/repository/docker/tylertsang442/bestbuy-order-service/general) | [Run](https://github.com/TylerTsang0047/CST8915-BestBuy-Final-Project/actions/runs/49062685297/job/150917746316) |
| Fulfillment Service | [Source](./fulfillment-service) | [Image](https://hub.docker.com/repository/docker/tylertsang442/bestbuy-fulfillment-service/general) | [Run](https://github.com/TylerTsang0047/CST8915-BestBuy-Final-Project/actions/runs/49062685297/job/150917746519) |

GitHub Actions uses a matrix strategy to independently build and
publish Docker images for each application component.

Each image is tagged with `latest` and its corresponding Git commit
SHA. Docker Hub credentials are securely stored using GitHub Actions
Secrets.

The automated build and publication workflow is available in
[.github/workflows/cicd.yml](./.github/workflows/cicd.yml).

Automated deployment to AKS remains incomplete due to the unresolved
Kubernetes deployment issue.

## 4. Azure Service Selection and Justification

| Azure Service | Reason for Selection | Trade-off |
|---|---|---|
| Azure Kubernetes Service | Supports container orchestration, independent deployments and scaling. | Increased configuration complexity and worker node costs. |
| Azure Service Bus Basic | Provides managed asynchronous messaging between the Order and Fulfillment services. | Limited advanced messaging features compared to higher tiers. |
| Azure Cosmos DB Serverless | Provides persistent MongoDB-compatible storage with consumption-based pricing. | Costs depend on database requests and storage consumption. |
| Azure Blob Storage | Provides inexpensive storage for exported order data. | Data must be exported again when orders change. |
| Azure Synapse Analytics | Provides managed serverless SQL analytics without dedicated compute infrastructure. | Query costs depend on the amount of data processed. |

These services reduce infrastructure management requirements while
supporting independent application components, persistent storage
and asynchronous communication.

## 5. Business Analytics

### Business Question

Which electronics products generate the most fulfilled sales revenue,
and how many units of each product have been sold?

### Analytics Implementation

The Order Service retrieves actual order records from Cosmos DB and
exports them as a CSV file to Azure Blob Storage.

Azure Synapse Analytics uses its built-in serverless SQL pool to
query the exported data.

```sql
SELECT
    product_name,
    SUM(quantity) AS units_sold,
    SUM(quantity * unit_price) AS revenue
FROM OPENROWSET(
    BULK 'https://stbestbuyfinaltyler.blob.core.windows.net/analytics/orders.csv',
    FORMAT = 'CSV',
    PARSER_VERSION = '2.0',
    HEADER_ROW = TRUE
)
WITH (
    order_id VARCHAR(100),
    product_name VARCHAR(200),
    quantity INT,
    unit_price DECIMAL(10,2),
    status VARCHAR(30)
) AS orders
WHERE status = 'fulfilled'
GROUP BY product_name
ORDER BY revenue DESC;
```

### Expected Results

The following results are expected from the controlled test dataset.

| Product | Units Sold | Revenue (CAD) |
|---|---:|---:|
| Gaming Laptop | 2 | $2,400.00 |
| Smart TV | 1 | $1,200.00 |
| PlayStation 5 | 1 | $750.00 |
| Headphones | 2 | $300.00 |
| **Total** | **6** | **$4,650.00** |

### Actual Results and Verification

![Orders CSV](screenshots/09-orders-csv.png)
![Orders SQL](screenshots/10-orders-sql.png)

The results are verified by comparing the Synapse query output against
the quantities, prices and fulfillment statuses of the original orders.

This information helps managers identify high-performing products
and make informed inventory and purchasing decisions.

## 6. Monthly Azure Cost Estimate

### Assumptions

- Region: Canada Central
- Currency: CAD
- Monthly workload: 10,000 orders
- Average items per order: 3
- One AKS worker node running 730 hours per month
- 100,000 Service Bus operations per month
- 1 million Cosmos DB request units per month
- 1 GB of database storage
- 1 GB of analytical storage
- 10 GB of data processed by Synapse per month
- 10 GB of outbound network traffic
- Student credits and discounts are excluded

### Estimated Monthly Costs

| Azure Service | Tier / Configuration | Monthly Cost (CAD) |
|---|---|---:|
| Azure Kubernetes Service | basic tier | $122.26 |
| Azure Virtual Machine | Standard_D2s_v5 | $490.10 |
| Azure Managed Disk | Standard SSD | $2.27 |
| Azure Load Balancer | Standard | $0.00 |
| Azure Service Bus | Basic | $1.00 |
| Azure Cosmos DB | Serverless | $5.00 |
| Azure Blob Storage | Standard LRS | $0.20 |
| Azure Synapse Analytics | Serverless SQL | $1.00 |
| Azure Bandwidth | Outbound traffic | $1.00 |
| **Total** | | **$622.83** |

Estimated infrastructure cost per order:

$622.83 / 10,000 = $0.062283 CAD per order.

These are preliminary budgeting estimates for the intended AKS
architecture and were calculated using the azure pricing calculator

### Pricing Sources

- [Azure Pricing Calculator](https://azure.microsoft.com/en-ca/pricing/calculator/)

## 7. Deployment Instructions

### Prerequisites

- Docker Desktop and Docker Compose
- Azure subscription
- Azure CLI
- Kubernetes CLI
- Git and GitHub
- Docker Hub account

### Azure Resources

| Resource | Configuration |
|---|---|
| Resource Group | rg-bestbuy-final |
| Service Bus Queue | order-queue |
| Cosmos DB Database | bestbuy |
| Cosmos DB Collection | orders |
| Blob Storage Container | analytics |
| Synapse Analytics | Built-in serverless SQL pool |

### Local Deployment

Clone the repository:

```bash
git clone https://github.com/TylerTsang0047/CST8915-BestBuy-Final-Project.git

cd CST8915-BestBuy-Final-Project
```

Create a `.env` file containing the Azure connection strings:

```dotenv
SERVICE_BUS_CONNECTION_STRING="YOUR_CONNECTION_STRING"
SERVICE_BUS_QUEUE_NAME=order-queue

MONGODB_URI="YOUR_CONNECTION_STRING"
MONGODB_DATABASE=bestbuy
MONGODB_COLLECTION=orders

AZURE_STORAGE_CONNECTION_STRING="YOUR_CONNECTION_STRING"
STORAGE_CONTAINER=analytics
```

Build and start the application:

```bash
docker compose up --build -d
```

Verify the running containers:

```bash
docker compose ps
```

Access the application:

- Customer Storefront: http://localhost:8080
- Employee Dashboard: http://localhost:8080/admin.html

### Intended Kubernetes Deployment

The Kubernetes manifests are available in the
[Deployment Files](./Deployment%20Files) directory.

- `namespace.yaml`: Creates the application namespace.
- `configmap.yaml`: Stores non-sensitive configuration.
- `secrets.example.yaml`: Provides a template for sensitive configuration.
- `deployment.yaml`: Defines application Deployments and Services.

Connect to the AKS cluster:

```bash
az login

az aks get-credentials --resource-group rg-bestbuy-final --name aks-bestbuy-final --overwrite-existing

kubectl get nodes
```

Create a local copy of `secrets.example.yaml` named
`secrets.local.yaml` and populate it with the Azure connection strings.
Do not commit this file to GitHub.

Update the Docker Hub usernames in the deployment manifest.

Apply the Kubernetes manifests:

```bash
kubectl apply -f "Deployment Files/namespace.yaml"

kubectl apply -f "Deployment Files/configmap.yaml"

kubectl apply -f "Deployment Files/secrets.local.yaml"

kubectl apply -f "Deployment Files/deployment.yaml"
```

Verify the deployment:

```bash
kubectl get pods -n bestbuy

kubectl get services -n bestbuy
```

Successful AKS deployment has not been verified.

## 8. Troubleshooting

### Kubernetes Deployment

An issue was encountered when attempting to deploy the application
using Kubernetes.

**Error encountered:**

![Kubernetes Error](screenshots/03-kubernetes-error.png)
![Kubernetes Error](screenshots/04-kubernetes-error.png)
![Kubernetes Error](screenshots/05-kubernetes-error.png)
![Kubernetes Error](screenshots/06-kubernetes-error.png)

**Troubleshooting performed:**

Attempted to fix using multiple different regions and VMs. in addition to this, attempted to create the kubernetes cluster with the Azure CLI.

**Alternative solution:**

Docker Compose was used as an alternative runtime environment to
demonstrate the application while maintaining integration with
Azure-managed services.

The Kubernetes manifests are included in the repository, but the
AKS deployment remains unresolved.


### GitHub Push Protection

GitHub rejected a commit because Azure credentials were detected
inside the Kubernetes Secret template.

```text
GH013: Repository rule violations found
Push cannot contain secrets
```

The corrective approach involved replacing credentials with
placeholders, excluding sensitive files through `.gitignore`
and removing credentials from the unpushed commit history.


## 9. Starter Code and Modifications

The project was inspired by the Algonquin Pet Store architecture
from CST8915 Lab 8.

Reference:
https://github.com/ramymohamed10/26F_CST8915_Lab8

Rather than directly reusing the original source code, a simplified
architecture was developed for the Best Buy retail scenario.

The main changes include:

- Replacing pet products with electronics.
- Combining the customer and employee interfaces into one component.
- Implementing backend services using Python Flask.
- Replacing RabbitMQ with Azure Service Bus.
- Replacing container-hosted MongoDB with Azure Cosmos DB.
- Adding Azure Blob Storage and Synapse Analytics for business analytics.
- Implementing automated Docker image publication using GitHub Actions.

## 10. Generative AI Disclosure

ChatGPT was used to assist with architecture design, application code,
Docker configuration, Kubernetes manifests, GitHub Actions workflows,
SQL queries, troubleshooting and documentation.

Implementation of the code, creation of the application code for this situation, bug fixes with application code and 


## 11. Manager Pitch Video

YouTube Video: [Youtube Video Link](https://youtu.be/LYfpRE6di0o)