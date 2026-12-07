# 0001: Run the pipeline on a self-hosted agent on a small Azure VM

**Status:** Accepted

## Context

The pipeline needs a machine with Python, Terraform, the Azure CLI, Java and five security tools. Azure DevOps offers Microsoft-hosted machines, but a new organization gets no free Microsoft-hosted jobs until it asks for a grant, and each run starts on a clean machine that has to download every tool again. One self-hosted job is free with no minute limit.

## Decision

Run every stage on one self-hosted agent: an Ubuntu 24.04 `Standard_B2ats_v2` VM in the organization's `Default` pool. The tools are installed once, at pinned versions with checksums (runbook Part E). The VM accepts SSH only from the owner's IP; the agent makes outgoing connections only.

## Consequences

- No pipeline cost on an Azure free account, and no waiting for a hosted-job grant.
- Runs start in seconds; tools are already on the machine.
- The VM is ours to patch. `apt-get upgrade` is part of setup; a long-lived setup would add unattended upgrades or rebuild the VM from an image.
- One agent means one job at a time, so stages run one after another. Fine for one team and one app.
- The agent holds no Azure secret: it gets a short-lived token per run from the service connection (ADR 0004).

## Alternatives considered

- **Microsoft-hosted agents:** simplest, but need the free-grant request and reinstall every tool on every run.
- **Running the tools from a container image:** one image would hold every tool, but adds Docker, which this project deliberately leaves out (ADR 0002).
