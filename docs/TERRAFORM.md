# Optional Terraform demonstration (AWS)

> **Status:** Validated configuration only. `fmt` and `validate` passed locally
> with Terraform 1.17.3. **No `plan` with credentials, no `apply`, and no AWS
> resources were run or created.** No AWS credentials were used and no cost was
> incurred. This is a learning example, not a production deployment.

## What the configuration describes

- A VPC `10.20.0.0/16` with DNS support and hostnames.
- One public subnet `10.20.1.0/24` that assigns public IP addresses.
- An internet gateway, a route table and a route-table association.
- A deliberately restricted security group:
  - SSH (port 22) only from `allowed_ssh_cidr`,
  - the application port only from `allowed_app_cidr`,
  - all outbound traffic so the instance can install packages.
- One `t3.micro` EC2 instance using an existing key pair and the latest Amazon
  Linux 2023 AMI.

The default CIDRs are `203.0.113.10/32`, a documentation-only placeholder from
the TEST-NET range. **Replace them with your own IP before any real use.** Never
use `0.0.0.0/0` for SSH.

## Files

| File | Purpose |
|------|---------|
| `terraform/providers.tf` | Terraform version constraint, AWS provider pin and default tags. |
| `terraform/variables.tf` | Region, names, instance type, key pair, restricted CIDRs and validation blocks. |
| `terraform/main.tf` | VPC, subnet, gateway, routes, security group and EC2 instance. |
| `terraform/outputs.tf` | VPC/subnet/SG IDs, public IP and an SSH example. |
| `terraform/terraform.tfvars.example` | Template for your own values (git-ignored when copied). |

## Input validation that was added

`variables.tf` now has `validation` blocks so mistakes are caught early:

| Variable | Rule |
|----------|------|
| `aws_region` | Must look like a region, for example `us-east-1`. |
| `project_name` | 3–31 lowercase letters, digits or hyphens. |
| `instance_type` | Must use the `family.size` form, for example `t3.micro`. |
| `allowed_ssh_cidr` | Must be a valid CIDR and must not be `0.0.0.0/0`. |
| `allowed_app_cidr` | Must be a valid CIDR and must not be `0.0.0.0/0`. |
| `app_port` | Must be a TCP port between 1 and 65535. |

### Important limitation of `validate`

`terraform validate` checks syntax, references and provider schema; it does **not**
evaluate variable values supplied with `-var`. In this session:

```bash
terraform validate -var='allowed_ssh_cidr=0.0.0.0/0'
```

still returned **Success**. That does not mean an open SSH rule is allowed: the
validation is enforced during `plan` and `apply`, when Terraform actually
evaluates the values. Treat `validate` as a syntax check, not a security check.

## Commands, explained

Run these from the repository root unless noted:

```bash
git clone https://github.com/mandalbikash52012-oss/CloudTaskOps.git && cd CloudTaskOps
cd terraform
```

### 1. Check formatting

```bash
terraform fmt -check -recursive
```

Reports files whose formatting differs from the standard style, without changing
them. This **passed**. Use `terraform fmt -recursive` to fix any reported files.

### 2. Initialise the provider

```bash
terraform init -backend=false
```

Downloads the AWS provider and prepares the working directory. `-backend=false`
skips remote state setup, which is fine for a local demonstration. This does not
create cloud resources. It was run previously in this workspace.

### 3. Validate the configuration

```bash
terraform validate
```

Output in this session: `Success! The configuration is valid.` It needs `init`
first but needs **no** AWS credentials. Remember the limitation above: no
variable values are evaluated here.

### 4. Supply your own values (not done with real values here)

```bash
cp terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars: existing key pair name and your own /32 CIDRs.
```

`terraform.tfvars` is git-ignored because it can contain environment-specific
data. `key_pair_name` has no default, so you must supply it deliberately.

### 5. Preview changes (not run with credentials)

```bash
terraform plan -var-file=terraform.tfvars
```

`plan` reads the real AWS state and shows exactly what **would** change; it still
creates nothing. It needs valid credentials (for example `aws configure --profile
demo` plus `AWS_PROFILE=demo`). **This was not run in this session.**

### 6. Apply — only with your explicit decision

```bash
terraform apply -var-file=terraform.tfvars
```

`apply` performs the changes and creates real, possibly billable resources.
**Do not run it without your explicit approval and a budget check.** It was not
run here.

### 7. Remove anything you created

```bash
terraform destroy -var-file=terraform.tfvars
```

Removes the resources managed in this workspace. Verify with a fresh `plan` that
nothing is left. Nothing needed destroying in this session because nothing was
created.

## Cost note

A `t3.micro` **may be free-tier eligible for new accounts**; otherwise it has a
small on-demand cost. Free-tier eligibility can change, and usage beyond limits
is billed — check the AWS pricing page yourself. No cost was incurred here.

## State file handling

No backend is configured, and `*.tfstate` files are git-ignored. That is fine for
a local exercise, but before any real use, configure a **remote encrypted
backend** (for example an S3 bucket with encryption and state locking) and secure
access to it. Terraform uses the state file to know what it owns; losing it makes
cleanup difficult.

## Safety rules

1. Never commit `*.tfstate`, `.terraform/` or a real `terraform.tfvars`;
   `.gitignore` already excludes them.
2. Never put AWS access keys in source code or environment files in this repo.
3. Keep `allowed_ssh_cidr` as a single `/32` where possible.
4. Validate that the plan contains only the expected resources before applying.
5. Delete resources after a demonstration with `terraform destroy`.

## Interview explanation

Terraform is declarative infrastructure as code: you describe the desired end
state, the AWS provider compares it with reality and computes a plan. `init`
installs providers, `validate` checks syntax, `plan` previews changes, `apply`
converges reality to the configuration, and `destroy` removes managed resources.
The state file is how Terraform tracks ownership. A passing `validate` is not
proof that variable values are safe — that is why `plan` matters.

## Related documentation

- [Local Kubernetes demo](KUBERNETES.md)
- [Local monitoring](MONITORING.md)
- [Proposed demonstration SLOs](SLO.md)
