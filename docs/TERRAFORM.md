# Optional Terraform demonstration (AWS)

> **Status:** Demonstration infrastructure only. `fmt` and `validate` were run
> locally. **`terraform plan -var-file=...` and `apply` were NOT run, and no AWS
> resource was provisioned by this project.** No credentials were used.

## What the configuration describes

- A VPC `10.20.0.0/16` with DNS support.
- One public subnet `10.20.1.0/24` that assigns public IPs.
- An internet gateway, route table and association.
- A security group that allows:
  - SSH (22) only from `allowed_ssh_cidr`,
  - the demo app port only from `allowed_app_cidr`,
  - all outbound traffic for package updates.
- One EC2 instance using the latest Amazon Linux 2023 AMI.

The default CIDRs are `203.0.113.10/32`, which is the documentation-only TEST-NET
range. **Replace them with your own IP before any real use.**

## Files

| File | Purpose |
|------|---------|
| `providers.tf` | Terraform version constraint, AWS provider pin and default tags. |
| `variables.tf` | Region, names, instance type, key pair and restricted CIDRs. |
| `main.tf` | VPC, subnet, gateway, routes, security group and EC2 instance. |
| `outputs.tf` | VPC/subnet/SG IDs, public IP and an SSH example. |
| `terraform.tfvars.example` | Template for your own values (git-ignored copy). |

## Commands, explained

```bash
cd /Users/bikashmandal/cloudtaskops/terraform

terraform fmt -check -recursive
```

Checks formatting without changing files. Use `terraform fmt -recursive` to fix.

```bash
terraform init -backend=false
```

Downloads the AWS provider plugin and initialises the working directory.
`-backend=false` skips remote state setup — appropriate for a local
demonstration. This does **not** create cloud resources.

```bash
terraform validate
```

Checks HCL syntax, references and provider schema. It needs `init` first but no
AWS credentials.

```bash
cp terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars: key pair name and your own /32 CIDRs
terraform plan -var-file=terraform.tfvars
```

`plan` reads AWS for current state and shows exactly what **would** change.
It still does not create anything. It needs valid AWS credentials configured
locally (for example `aws configure --profile demo` and `AWS_PROFILE=demo`).

```bash
terraform apply -var-file=terraform.tfvars   # ONLY with explicit approval
```

`apply` performs the changes and creates real, possibly billable resources.
**Do not run this without your explicit decision and a budget check.**

```bash
terraform destroy -var-file=terraform.tfvars
```

Removes the resources that Terraform created in this workspace. Verify with
`terraform plan` that the result is empty afterwards.

## Safety rules

1. Never commit `*.tfstate`, `.terraform/` or real `terraform.tfvars`.
   `.gitignore` already excludes them.
2. Never put AWS access keys in source code or environment files in this repo.
3. Keep `allowed_ssh_cidr` as a single `/32` where possible.
4. Check the AWS Free Tier page yourself; "free tier eligible" can change and
   usage beyond limits is billed.
5. Delete resources after the demonstration with `terraform destroy`.

## Interview explanation

Terraform is declarative infrastructure as code: you describe the desired end
state, Terraform's AWS provider compares it with the real state and computes a
plan. `init` installs providers, `validate` checks syntax, `plan` previews
changes, `apply` converges reality to your configuration, and `destroy` removes
managed resources. The state file is how Terraform knows what it owns.
