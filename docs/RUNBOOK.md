# Runbook: build and run the pipeline yourself

This guide starts from nothing and ends with the fleet-status app running on Azure, deployed by an Azure DevOps pipeline that blocks insecure changes. You don't need to know Azure, Terraform or Linux. Every step says **what to do**, **why**, and **how to check it worked**.

**Time:** about 2 hours the first time.
**Cost:** can be zero on an Azure free account. Read [Part L](#part-l-costs-and-clean-up) before you start.

## Contents

| Part | What you do | Where |
|---|---|---|
| [A](#part-a-what-you-need) | Get the three free accounts | Browser |
| [B](#part-b-copy-the-code-to-your-github) | Copy the code to your GitHub | GitHub |
| [C](#part-c-create-storage-for-terraforms-memory) | Create storage for Terraform's memory (the "state") | Azure Cloud Shell |
| [D](#part-d-create-the-build-machine) | Create a small Linux machine to run the pipeline | Azure portal |
| [E](#part-e-install-the-tools-on-the-build-machine) | Install the security tools on it | SSH to the machine |
| [F](#part-f-join-the-build-machine-to-azure-devops) | Join it to Azure DevOps as a self-hosted agent | Azure DevOps + SSH |
| [G](#part-g-let-the-pipeline-sign-in-to-azure) | Let the pipeline sign in to Azure without a password | Azure DevOps + Cloud Shell |
| [H](#part-h-add-an-approval-before-changes) | Add a "person must approve" step before Azure is changed | Azure DevOps |
| [I](#part-i-set-your-values-and-run-the-pipeline) | Set your values and run the pipeline | GitHub + Azure DevOps |
| [J](#part-j-watch-each-gate-block-a-bad-change) | Watch each gate block a bad change | GitHub |
| [K](#part-k-if-something-goes-wrong) | If something goes wrong | |
| [L](#part-l-costs-and-clean-up) | Costs and clean-up | |

## How the pieces fit

```text
 You change code on GitHub
          │
          ▼
 Azure DevOps pipeline (azure-pipelines.yml) ──runs on──► your build machine (Azure VM, Part D-F)
   1. Checks  : unit tests + gates 1-5 on the code      (tools installed in Part E)
   2. Plan    : Terraform works out what it would change
   3. Apply   : a person approves (Part H), Terraform creates the web app
   4. Deploy  : the app's code is uploaded
   5. Scan    : gate 6, ZAP tests the live website
          │
          ▼
 https://<your-app>.azurewebsites.net   (Azure App Service, free F1 plan)
```

A pull request runs only stages 1 and 2, so nothing in Azure changes until the change is merged into `main`. GitHub also runs the same tests and gates on its own machines (`.github/workflows/ci.yml`), so every pull request shows a result on GitHub too.

**Words you'll meet**

| Word | Meaning |
|---|---|
| Pipeline | A list of steps that runs by itself every time the code changes |
| Gate | A step that stops the pipeline when it finds a problem |
| Agent | The machine that runs the pipeline's steps. "Self-hosted" means it's your machine, not Microsoft's |
| Terraform | A tool that creates cloud resources from text files (`infra/*.tf`), so the setup is repeatable and reviewable |
| State | Terraform's record of what it created. It must be kept somewhere safe and shared, so we put it in Azure Storage |
| Service connection | How Azure DevOps signs in to your Azure subscription |
| Resource group | A folder in Azure. Delete the folder and everything in it is deleted |

---

## Part A: What you need

Create these accounts first. All three have a free option.

| Account | Why you need it | Sign up |
|---|---|---|
| **GitHub** | Holds the code. Azure DevOps reads it from here. | [github.com/signup](https://github.com/signup) |
| **Azure** subscription | Runs the build machine, the Terraform state storage and the web app. A free account gives free VM hours for 12 months and a USD 200 credit for 30 days. | [Azure free account](https://azure.microsoft.com/free/) |
| **Azure DevOps** organization | Runs the pipeline and asks for approval before changes. 1 self-hosted agent job is free, with no minute limit. | [Create an organization](https://learn.microsoft.com/azure/devops/organizations/accounts/create-organization) |

Then, in Azure DevOps, create a project:

1. Go to `https://dev.azure.com/<your-organization>` and select **+ New project**.
2. Name it `fleet-status`, keep **Private**, select **Create**.

*Why:* a project holds the pipeline, its connections and its approvals. [Create a project](https://learn.microsoft.com/azure/devops/organizations/projects/create-project)

**On your own computer** you need only a web browser and a terminal that has `ssh`. Windows 10/11 has `ssh` built in: use **PowerShell** or [Windows Terminal](https://learn.microsoft.com/windows/terminal/install). Everything else is installed on the build machine.

---

## Part B: Copy the code to your GitHub

1. Open [github.com/gaurangpatni/devsecops-secure-pipeline](https://github.com/gaurangpatni/devsecops-secure-pipeline).
2. Select **Fork** → **Create fork**.

*Why:* the pipeline runs on changes to *your* copy, and you need to be able to edit it.

*Check:* you have `https://github.com/<your-user>/devsecops-secure-pipeline`. Open the **Actions** tab and select **I understand my workflows, go ahead and enable them**, so GitHub's checks run on your copy too.

---

## Part C: Create storage for Terraform's memory

Terraform writes down what it created in a **state file**. If that file sits only on one machine it can be lost, and two runs at the same time could overwrite each other. An Azure Storage account keeps it safe, locks it during a run, and lets the pipeline sign in to it without a key.

We use **Azure Cloud Shell**: a terminal in the browser that is already signed in to your Azure account, so there is nothing to install.

1. Open the [Azure portal](https://portal.azure.com) and select the **Cloud Shell** icon (`>_`) in the top bar. Choose **Bash**. If it asks about storage, choose **No storage account required** and select your subscription.
2. Pick a storage account name: 3-24 characters, **lowercase letters and numbers only**, unique across all of Azure. For example `sttfstate` + your initials + 4 digits: `sttfstategp4821`.
3. Paste this, with your name in the first line:

```bash
STATE_SA=sttfstategp4821          # <-- your storage account name
az group create --name rg-tfstate --location centralindia
az storage account create --name "$STATE_SA" --resource-group rg-tfstate \
  --location centralindia --sku Standard_LRS \
  --min-tls-version TLS1_2 --allow-blob-public-access false \
  --allow-shared-key-access false
az storage container-rm create --storage-account "$STATE_SA" \
  --resource-group rg-tfstate --name tfstate
```

*What each line does:*

- `az group create` makes a resource group (a folder) called `rg-tfstate` for the state, separate from the app, so deleting the app never deletes its history.
- `az storage account create` makes the storage. `Standard_LRS` is the cheapest copy option. The last three settings turn off old TLS, public access and **shared keys** (master passwords for the whole account). With shared keys off, only signed-in identities with a role can read the state.
- `az storage container-rm create` makes a container (a folder inside the storage) called `tfstate`. It's created through Azure Resource Manager, so it works even with shared keys off.

*Check:* the last command prints JSON containing `"name": "tfstate"`.

*Write down* your storage account name. You need it in Part G and Part I.

Docs: [Store Terraform state in Azure Storage](https://learn.microsoft.com/azure/developer/terraform/store-state-in-azure-storage), [Azure Cloud Shell](https://learn.microsoft.com/azure/cloud-shell/overview)

---

## Part D: Create the build machine

The pipeline needs a machine to run on. Microsoft offers hosted machines, but **new Azure DevOps organizations get no free Microsoft-hosted jobs until they request them**, while **1 self-hosted job is free with no time limit**. A small Linux VM that you set up once is also where the security tools live, so every run uses the same versions.

Docs: [Free parallel jobs](https://learn.microsoft.com/azure/devops/pipelines/licensing/concurrent-jobs), [Create a Linux VM in the portal](https://learn.microsoft.com/azure/virtual-machines/linux/quick-create-portal)

1. In the Azure portal, search for **Virtual machines** → **+ Create** → **Azure virtual machine**.
2. **Basics** tab:

| Field | Value | Why |
|---|---|---|
| Resource group | **Create new**: `rg-build-agent` | Its own folder, easy to delete later |
| Virtual machine name | `vm-build-agent` | |
| Region | `(Asia Pacific) Central India` (or the region nearest you) | |
| Availability options | No infrastructure redundancy required | A build machine doesn't need a spare copy |
| Security type | Trusted launch virtual machines | Default; protects the boot process |
| Image | **Ubuntu Server 24.04 LTS - x64 Gen2** | Supported by the Azure DevOps agent and every tool here |
| Size | **Standard_B2ats_v2** (2 vCPUs, 1 GiB memory) | Included in the free account's 750 hours/month. It must be **x64**: the tools below are x64 builds, so don't pick the Arm-based B2pts v2 |
| Authentication type | SSH public key | No password that can be guessed |
| Username | `azureuser` | |
| SSH public key source | Generate new key pair, name `vm-build-agent_key` | |
| Public inbound ports | Allow selected ports → **SSH (22)** | You connect with SSH to install the tools. We restrict it to your IP in step 5 |

3. **Disks** tab: keep the default OS disk. *Why:* the free account includes managed disk storage; check [Part L](#part-l-costs-and-clean-up) for what your account covers.
4. Select **Review + create** → **Create** → **Download private key and create resource**. Keep the `.pem` file safe: it is the only way to sign in.
5. When it says **Your deployment is complete**, select **Go to resource**, then **Networking** → **Network settings**. Open the inbound rule for port 22 and set **Source** to **My IP address**. Select **Save**.

*Why step 5:* the machine needs a public IP address so it can reach GitHub, Azure DevOps and the tool downloads. By default anyone on the internet could try to SSH to it. Limiting SSH to your own IP closes that door. The agent itself only makes **outgoing** connections, so no other inbound port is needed.

*Check:* the VM **Overview** page shows **Status: Running** and a **Public IP address**. Write the IP down.

### Connect to it

On your computer, in PowerShell (Windows) or Terminal (Mac/Linux):

```bash
ssh -i <path-to>/vm-build-agent_key.pem azureuser@<public-ip>
```

Type `yes` the first time. *Check:* the prompt changes to `azureuser@vm-build-agent:~$`. Every command in Parts E and F runs in this SSH window.

Docs: [Connect to a Linux VM](https://learn.microsoft.com/azure/virtual-machines/linux-vm-connect). If Windows says the key file permissions are too open, see [Part K](#part-k-if-something-goes-wrong).

---

## Part E: Install the tools on the build machine

Each block below installs one thing. Paste them one at a time and run the check after each, so if something fails you know which one. Versions are pinned so this machine, GitHub's checks and anyone else running this get the same results.

### E1. Update the machine and add a swap file

```bash
sudo apt-get update && sudo apt-get upgrade -y
sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile
sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

*Why:* `upgrade` installs the latest security fixes. The VM has 1 GiB of memory; ZAP (a Java program) and Checkov can need more for a moment. A 2 GB **swap file** lets the machine borrow disk space as extra memory instead of stopping the job.

*Check:* `free -h` shows a `Swap:` line of `2.0Gi`.

### E2. Basic tools: Git, Python, pipx, Java

```bash
sudo apt-get install -y git curl unzip python3-venv pipx openjdk-17-jre-headless
```

| Package | Why |
|---|---|
| `git` | The agent downloads your code with Git |
| `curl`, `unzip` | Download and unpack the tools below |
| `python3-venv` | The unit tests run in a separate Python environment with only the app's libraries |
| `pipx` | Runs each Python tool (Bandit, pip-audit, Checkov) at a pinned version in its own environment, so their libraries don't clash with each other or the app |
| `openjdk-17-jre-headless` | ZAP is written in Java and needs Java 17 or newer |

*Check:* `git --version`, `python3 --version` (3.12), `pipx --version`, `java -version` (17) each print a version.

Docs: [pipx](https://pipx.pypa.io/stable/installation/)

### E3. Terraform 1.17.3

```bash
cd /tmp
curl -sSLO https://releases.hashicorp.com/terraform/1.17.3/terraform_1.17.3_linux_amd64.zip
curl -sSLO https://releases.hashicorp.com/terraform/1.17.3/terraform_1.17.3_SHA256SUMS
sha256sum --check --ignore-missing terraform_1.17.3_SHA256SUMS
sudo unzip -o terraform_1.17.3_linux_amd64.zip terraform -d /usr/local/bin
rm terraform_1.17.3_*
```

*Why:* Terraform creates the Azure resources from `infra/`. The `sha256sum --check` line compares the download with the checksum HashiCorp publishes, so a damaged or tampered file is refused before it runs.

*Check:* the check prints `terraform_1.17.3_linux_amd64.zip: OK`, and `terraform version` prints `Terraform v1.17.3`.

Docs: [Install Terraform](https://developer.hashicorp.com/terraform/install)

### E4. Azure CLI

```bash
curl -sL https://aka.ms/InstallAzureCLIDeb | sudo bash
```

*Why:* the pipeline's Azure steps (`AzureCLI@2`) use the Azure CLI to sign in as the service connection and hand that sign-in to Terraform. This one-line script is Microsoft's documented install for Ubuntu.

*Check:* `az version` prints a version table.

Docs: [Install the Azure CLI on Linux](https://learn.microsoft.com/cli/azure/install-azure-cli-linux)

### E5. Gitleaks 8.30.1 and Trivy 0.77.0

```bash
cd /tmp
curl -sSLo gitleaks.tar.gz https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz
echo "551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb  gitleaks.tar.gz" | sha256sum --check
curl -sSLo trivy.tar.gz https://github.com/aquasecurity/trivy/releases/download/v0.77.0/trivy_0.77.0_Linux-64bit.tar.gz
echo "c9504e6ff8184b91e8e7266c84ad8538f76347f1e5488e07cb083855883cd9a6  trivy.tar.gz" | sha256sum --check
sudo tar -xzf gitleaks.tar.gz -C /usr/local/bin gitleaks
sudo tar -xzf trivy.tar.gz -C /usr/local/bin trivy
rm gitleaks.tar.gz trivy.tar.gz
```

*Why:* both are single programs. Gitleaks finds secrets (gate 1); Trivy finds vulnerable libraries (gate 4) and writes the SBOM. Same checksums as the GitHub workflow.

*Check:* both checks print `OK`; `gitleaks version` prints `8.30.1`; `trivy --version` prints `Version: 0.77.0`.

Docs: [Gitleaks](https://github.com/gitleaks/gitleaks), [Trivy installation](https://trivy.dev/latest/getting-started/installation/)

### E6. OWASP ZAP 2.17.1

```bash
cd /tmp
curl -sSLo zap.tar.gz https://github.com/zaproxy/zaproxy/releases/download/v2.17.1/ZAP_2.17.1_Linux.tar.gz
echo "422ef5424c291a6ed7154894e83df3f4e6fbad511465c0ceaf0fc47b0eb24a58  zap.tar.gz" | sha256sum --check
sudo mkdir -p /opt/zap
sudo tar -xzf zap.tar.gz -C /opt/zap --strip-components=1
rm zap.tar.gz
```

*Why:* ZAP visits the live website the way a browser would and reports weaknesses such as missing security headers (gate 6). The pipeline calls it at `/opt/zap/zap.sh`.

*Check:* `/opt/zap/zap.sh -cmd -version` prints `2.17.1` (the first start takes about 30 seconds).

Docs: [ZAP download](https://www.zaproxy.org/download/), [ZAP Automation Framework](https://www.zaproxy.org/docs/automate/automation-framework/)

### E7. Warm up the Python tools (optional)

```bash
pipx run --spec bandit==1.9.4 bandit --version
pipx run --spec pip-audit==2.10.1 pip-audit --version
pipx run --spec checkov==3.4.14 checkov --version
```

*Why:* `pipx run` downloads each tool the first time and keeps it for later runs. Doing it now makes the first pipeline run faster and shows any problem here instead of in the pipeline.

*Check:* each prints its version (Checkov takes a minute).

---

## Part F: Join the build machine to Azure DevOps

The Azure DevOps **agent** is a small program that waits for pipeline jobs and runs them on this machine. Every organization has an agent pool called **Default**; the pipeline uses it.

Docs: [Self-hosted Linux agents](https://learn.microsoft.com/azure/devops/pipelines/agents/linux-agent), [Agent pools](https://learn.microsoft.com/azure/devops/pipelines/agents/pools-queues)

### F1. Create a short-lived token for the setup

1. In Azure DevOps, select **User settings** (the person icon, top right) → **Personal access tokens** → **+ New Token**.
2. Name `agent-setup`, **Expiration**: 7 days, **Scopes**: Custom defined → **Agent Pools: Read & manage**. Select **Create** and copy the token.

*Why:* the agent uses this token **once**, to register itself. After that it uses its own credential, so the token can expire. Giving it only the "Agent Pools" scope means it can't be used to read your code or change pipelines. Don't paste it anywhere except the prompt in F3.

Docs: [Personal access tokens](https://learn.microsoft.com/azure/devops/organizations/accounts/use-personal-access-tokens-to-authenticate)

### F2. Download the agent

1. In Azure DevOps, select **Organization settings** (bottom left) → **Agent pools** → **Default** → **New agent** → **Linux** → **x64**.
2. Next to **Download**, select the copy icon to copy the download URL.
3. In your SSH window:

```bash
mkdir -p ~/agent && cd ~/agent
curl -sSLo agent.tar.gz '<paste the download URL here>'
tar -xzf agent.tar.gz && rm agent.tar.gz
sudo ./bin/installdependencies.sh
```

*Why:* the download page always offers the current agent version (4.x). `installdependencies.sh` adds the system libraries the agent needs.

### F3. Register it

```bash
./config.sh
```

Answer the prompts:

| Prompt | Answer |
|---|---|
| Accept the license? | `Y` |
| Server URL | `https://dev.azure.com/<your-organization>` |
| Authentication type | press Enter (PAT) |
| Personal access token | paste the token from F1 (it won't be shown) |
| Agent pool | press Enter (`Default`) |
| Agent name | press Enter (`vm-build-agent`) |
| Work folder | press Enter (`_work`) |

### F4. Run it as a service

```bash
sudo ./svc.sh install azureuser
sudo ./svc.sh start
```

*Why:* as a service, the agent starts by itself whenever the VM starts and keeps running after you close SSH. It runs as `azureuser` (never as root), the same user that set up pipx in Part E.

*Check:* `sudo ./svc.sh status` shows `active (running)`. In Azure DevOps, **Organization settings** → **Agent pools** → **Default** → **Agents** shows `vm-build-agent` as **Online**.

You can close the SSH window now.

---

## Part G: Let the pipeline sign in to Azure

The pipeline has to create resources in your Azure subscription. A **service connection** with **workload identity federation** does that without any password or secret: for each run, Azure DevOps gets a short-lived token that Azure trusts, and the token expires on its own.

Docs: [Connect to Azure with an ARM service connection](https://learn.microsoft.com/azure/devops/pipelines/library/connect-to-azure)

### G1. Create the service connection

1. In your Azure DevOps project, select **Project settings** → **Service connections** → **Create service connection** → **Azure Resource Manager** → **Next**.
2. Fill in:

| Field | Value | Why |
|---|---|---|
| Identity type (method) | App registration (automatic) | Azure DevOps creates the identity for you. You need the **Owner** role on the subscription, which the account that created the subscription has |
| Credential | Workload identity federation | No secret to store, leak or rotate |
| Scope level | Subscription | Terraform creates a new resource group, so it needs the subscription |
| Subscription | your subscription | |
| Resource group | leave empty | |
| Service connection name | `azure-fleet-status` | The pipeline looks for exactly this name |
| Grant access permission to all pipelines | **leave unticked** | Only pipelines you approve can use it; you'll approve this one on the first run |

3. Select **Save**.

*What you get:* an identity in Microsoft Entra ID with the **Contributor** role on your subscription. Contributor can create and delete resources but can't give permissions to anyone.

### G2. Let it read and write the Terraform state

With shared keys switched off (Part C), the identity needs a data role on the state storage.

1. Open the new service connection and select **Manage App registration** (it opens the identity in the Azure portal). Copy the **Application (client) ID**. If you don't see that link: Azure portal → **Microsoft Entra ID** → **App registrations** → **All applications**, and open the one whose name starts with your Azure DevOps organization and project names.
2. In **Cloud Shell**:

```bash
STATE_SA=sttfstategp4821                      # <-- your storage account name
SC_APP_ID=00000000-0000-0000-0000-000000000000 # <-- Application (client) ID from step 1
az role assignment create --role "Storage Blob Data Contributor" \
  --assignee "$SC_APP_ID" \
  --scope "$(az storage account show --name "$STATE_SA" --resource-group rg-tfstate --query id -o tsv)"
```

*Why:* **Storage Blob Data Contributor** lets the pipeline read and write files in this one storage account, and nothing else. Scoping the role to the account, not the subscription, keeps it small.

*Check:* the command prints JSON with `"roleDefinitionName": "Storage Blob Data Contributor"`. Role changes can take up to 10 minutes to apply.

Docs: [Assign Azure roles with the CLI](https://learn.microsoft.com/azure/role-based-access-control/role-assignments-cli)

---

## Part H: Add an approval before changes

The **Apply** stage uses an **environment** called `dev`. An approval check on that environment pauses the run until a person has read the Terraform plan and selected **Approve**. Nothing in Azure changes without a human decision.

1. In Azure DevOps, select **Pipelines** → **Environments** → **New environment** (or **Create environment**).
2. Name `dev`, Resource **None**, select **Create**.
3. In the environment, select **⋮** (top right) → **Approvals and checks** → **+** → **Approvals** → **Next**.
4. Add yourself under **Approvers**. Select **Create**.

*Check:* the environment's **Approvals and checks** tab lists **Approvals** with your name.

Docs: [Environments](https://learn.microsoft.com/azure/devops/pipelines/process/environments), [Approvals and checks](https://learn.microsoft.com/azure/devops/pipelines/process/approvals)

---

## Part I: Set your values and run the pipeline

### I1. Put your values in the pipeline file

On GitHub, open your fork → `azure-pipelines.yml` → the pencil icon (**Edit this file**). In the `variables:` section change two lines:

```yaml
  appName: 'fleet-status-gp4821'              # <-- lowercase, unique
  stateStorageAccount: 'sttfstategp4821'      # <-- your name from Part C
```

| Variable | Rule | Why |
|---|---|---|
| `appName` | 3-40 characters, lowercase letters, numbers and hyphens | It becomes `https://<appName>.azurewebsites.net`, which must be unique across Azure. Terraform refuses anything else (the check is in `infra/variables.tf`), so the placeholder `fleet-status-CHANGE-ME` fails on purpose |
| `stateStorageAccount` | exactly the name you created | Where Terraform keeps its state |

Leave `serviceConnection` (`azure-fleet-status`), `agentPool` (`Default`) and `stateResourceGroup` (`rg-tfstate`) as they are if you used the names in this guide.

Select **Commit changes** → **Commit directly to the main branch** → **Commit changes**.

### I2. Create the pipeline in Azure DevOps

1. In your project select **Pipelines** → **New pipeline** (or **Create Pipeline**).
2. **Where is your code?** → **GitHub**. Sign in and approve the **Azure Pipelines** app for your fork when GitHub asks.
3. Select your `devsecops-secure-pipeline` repository.
4. **Configure** → **Existing Azure Pipelines YAML file** → Branch `main`, Path `/azure-pipelines.yml` → **Continue** → **Run**.

*Why:* Azure DevOps now runs this file on every push to `main` and every pull request to `main`.

Docs: [Build GitHub repositories](https://learn.microsoft.com/azure/devops/pipelines/repos/github)

### I3. Watch the first run

1. **First run only:** the run may show **This pipeline needs permission to access a resource** (the service connection, and maybe the environment or agent pool). Select **View** → **Permit** for each. This is the "leave unticked" choice from Part G: you decide which pipeline may use them.
2. **Stage 1 (Checks)** runs the tests and gates 1-5 (about 3-5 minutes). Select it to see each gate.
3. **Stage 2 (Plan)** shows what Terraform will create: 1 resource group, 1 App Service plan, 1 web app.
4. **Stage 3 (Apply)** waits for you. Read the plan in stage 2, then select **Review** → **Approve**.
5. **Stage 4 (Deploy)** uploads the code. App Service installs the libraries from `requirements.txt` and starts the app with Gunicorn.
6. **Stage 5 (Scan)** waits for `/health` to answer, then ZAP scans the live site (gate 6).

*Check:*

- All five stages are green.
- `https://<appName>.azurewebsites.net` shows **fleet-status** and **Robotaxis reporting: 3**.
- `https://<appName>.azurewebsites.net/vehicles` returns the fleet as JSON.
- The run's **Artifacts** hold `sbom` (the list of every library in the release), `tfplan` and `zap-report` (open `zap-report.html` in a browser).

The first run takes longer: Terraform downloads its Azure provider and App Service builds the app for the first time. On the free plan the app sleeps when idle, so the first visit after a while takes up to a minute.

### I4. Protect main on GitHub (recommended)

On GitHub, **Settings** → **Branches** → **Add branch ruleset** (or **Add rule**) for `main`: require a pull request and require the status check **Quality gate**. Then nobody, including you, can merge a change that failed a gate.

---

## Part J: Watch each gate block a bad change

A gate is only useful if it really stops bad changes. Try each one on a **throwaway branch**: make one bad change in the GitHub web editor, open a pull request, watch it go red, then close it **without merging**.

For each test: open the file on GitHub → pencil icon → make the change → **Commit changes** → **Create a new branch for this commit and start a pull request** → **Propose changes** → **Create pull request**. GitHub's **ci** checks and the Azure DevOps pipeline (stages 1-2 only, Azure is not changed) both run.

| Gate | Bad change to make | What you should see |
|---|---|---|
| 1. Secrets (Gitleaks) | Create a file `app/settings.py` with one line: `aws_access_key_id = ` followed by `AKIA` and 16 capital letters or digits, for example `AKIA` + `XK2WQ3T7RLMZP4VN` written together. It's fake, but has the shape of a real AWS key | Gate 1 fails: `leaks found: 1`, rule `aws-access-token`, value shown as `REDACTED` |
| 2. Risky code (Bandit) | In `app/app.py` add at the end: `import subprocess` and `subprocess.run(input("cmd: "), shell=True)` | Gate 2 fails with `B602` (shell=True), `B404` |
| 3. Vulnerable libraries (pip-audit) | In `app/requirements.txt` add a line `urllib3==1.26.4` | Gate 3 fails: `Found 20 known vulnerabilities in 1 package` |
| 4. Vulnerable libraries (Trivy) | Same change as gate 3 | Gate 4 fails: High-severity CVEs in `urllib3` with fixed versions listed |
| 5. Infrastructure (Checkov) | In `infra/main.tf` change `https_only = true` to `https_only = false` | Gate 5 fails: `CKV_AZURE_14` "Ensure web app redirects all HTTP traffic to HTTPS" |
| 6. Live app (ZAP) | In `app/app.py` delete the `"Content-Security-Policy": ...` line | Unit tests fail first (they check every header). On GitHub, the **Gate 6 - Running app (ZAP)** job also fails: `Content Security Policy (CSP) Header Not Set` (Medium) |

After each test: **Close pull request** → **Delete branch**. *Why delete:* Gitleaks reads the history of what it checks out; once the branch is gone, the fake key is gone from what the pipeline sees. Never merge the gate 1 test.

*What this proves:* each gate stops the kind of problem it is there for, and the **Quality gate** check on GitHub turns red with it.

---

## Part K: If something goes wrong

| Symptom | Cause | Fix |
|---|---|---|
| SSH on Windows: `UNPROTECTED PRIVATE KEY FILE` | Windows lets other users read the `.pem` file | In PowerShell: `icacls <key>.pem /inheritance:r` then `icacls <key>.pem /grant:r "$($env:USERNAME):(R)"` |
| SSH: `Connection timed out` | Your IP changed since Part D step 5 | VM → **Networking** → edit the port 22 rule → **Source: My IP address** again |
| Run waits: `No agent found in pool Default` | The VM is stopped, or the agent service isn't running | Start the VM; then SSH in and run `cd ~/agent && sudo ./svc.sh status`, `sudo ./svc.sh start` |
| `az storage account create`: `MissingSubscriptionRegistration` | New subscriptions sometimes haven't turned on the Storage service | `az provider register --namespace Microsoft.Storage`, wait 2 minutes, run again |
| Plan: `AuthorizationPermissionMismatch` or `403` on the state | The Part G2 role is missing or not applied yet | Check the client ID in G2; wait 10 minutes; re-run the stage |
| Plan: `app_name` validation error | `appName` still has the placeholder or capital letters | Part I1 |
| Apply: `The name ... is already in use` / `Conflict` | Someone else has that app name | Pick another `appName` (Part I1) |
| Apply: limit or quota for the **Free** plan | The subscription already has a free Linux plan in that region | Delete the other free plan, or add `-var="location=southindia"` to the `terraform plan` line |
| Deploy succeeds but the site shows an error | App Service is still installing libraries, or the app failed to start | Wait 2 minutes. Then portal → your web app → **Log stream** |
| Scan: ZAP exits with `java.lang.OutOfMemoryError` | 1 GiB VM without swap | Check `free -h` shows swap (Part E1) |
| Stage 1 passes on GitHub but fails on the agent | A tool on the VM has a different version | Re-run the matching block in Part E and its check |

More help: [Troubleshoot pipeline runs](https://learn.microsoft.com/azure/devops/pipelines/troubleshooting/troubleshooting), [Configure a Python app on App Service](https://learn.microsoft.com/azure/app-service/configure-language-python)

---

## Part L: Costs and clean-up

### What it costs

| Item | Cost |
|---|---|
| Azure DevOps: 1 self-hosted parallel job | Free |
| App Service **F1** plan and web app | Free (shared CPU, 60 CPU minutes a day) |
| VM `Standard_B2ats_v2` + its OS disk | Free for 750 hours a month for 12 months on an Azure **free account**. 750 hours covers one VM running all month |
| VM public IP address | Small hourly charge on some accounts. Check **Cost Management** after the first day |
| Storage account with one small state file | A few cents a month at most |
| GitHub Actions on a public repository | Free |

How to check: Azure portal → **Cost Management** → **Cost analysis**, filtered by resource group. Free-account credit and free amounts are under **Subscriptions** → your subscription → **Overview**. Docs: [Avoid charges with your free account](https://learn.microsoft.com/azure/cost-management-billing/manage/avoid-charges-free-account), [App Service pricing](https://azure.microsoft.com/pricing/details/app-service/linux/)

**Pay-as-you-go account without free VM hours?** Select **Stop** on the VM when you're not using the pipeline (a stopped VM isn't billed for compute), and **Start** it before you push a change. Runs wait in the queue until the agent is online.

### Scanning your own app only

ZAP sends ordinary web requests to the address in `TARGET_URL`. Point it only at an app you own. Azure allows testing your own resources without asking first, within its rules: [Penetration testing rules of engagement](https://learn.microsoft.com/azure/security/fundamentals/pen-testing).

### Clean up everything

In **Cloud Shell**, with your app name:

```bash
az group delete --name rg-fleet-status-gp4821 --yes --no-wait   # the web app (rg-<appName>)
az group delete --name rg-build-agent --yes --no-wait           # the VM, its disk and public IP
az group delete --name rg-tfstate --yes --no-wait               # the Terraform state
```

*Why this order:* the app first, while its state still exists. If you deleted the state first and later re-ran the pipeline, Terraform would try to create a web app that already exists.

Then:

- Azure DevOps: **Organization settings** → **Agent pools** → **Default** → **Agents** → remove `vm-build-agent`.
- Azure DevOps: **Project settings** → **Service connections** → delete `azure-fleet-status`. This also removes its app registration.
- Azure DevOps: **User settings** → **Personal access tokens** → revoke `agent-setup` if it hasn't expired.

*Check:* Azure portal → **Resource groups** no longer lists the three groups.
