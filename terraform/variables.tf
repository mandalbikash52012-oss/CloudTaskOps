variable "aws_region" {
  description = "AWS region for the demonstration infrastructure."
  type        = string
  default     = "us-east-1"

  validation {
    condition     = can(regex("^[a-z]{2}(-[a-z]+)+-[0-9]$", var.aws_region))
    error_message = "aws_region must look like a valid region, for example us-east-1."
  }
}

variable "project_name" {
  description = "Prefix used in resource names and tags."
  type        = string
  default     = "cloudtaskops-demo"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,30}$", var.project_name))
    error_message = "project_name must be 3-31 lowercase letters, digits or hyphens."
  }
}

variable "instance_type" {
  description = "EC2 instance type. t3.micro may be free-tier eligible for new accounts."
  type        = string
  default     = "t3.micro"

  validation {
    condition     = can(regex("^[a-z][a-z0-9]+[.][a-z0-9]+$", var.instance_type))
    error_message = "instance_type must use the AWS family.size form, for example t3.micro."
  }
}

variable "key_pair_name" {
  description = "Name of an existing EC2 key pair used for SSH access."
  type        = string
  # No default: you must supply this deliberately in terraform.tfvars.
}

variable "allowed_ssh_cidr" {
  description = "Restrict SSH access to one IP/CIDR. 203.0.113.10/32 is a documentation-only placeholder."
  type        = string
  default     = "203.0.113.10/32"

  validation {
    condition     = can(cidrhost(var.allowed_ssh_cidr, 0)) && var.allowed_ssh_cidr != "0.0.0.0/0"
    error_message = "allowed_ssh_cidr must be a valid CIDR and must not be 0.0.0.0/0."
  }
}

variable "allowed_app_cidr" {
  description = "Restrict application port access. Documentation-only placeholder by default."
  type        = string
  default     = "203.0.113.10/32"

  validation {
    condition     = can(cidrhost(var.allowed_app_cidr, 0)) && var.allowed_app_cidr != "0.0.0.0/0"
    error_message = "allowed_app_cidr must be a valid CIDR and must not be 0.0.0.0/0."
  }
}

variable "app_port" {
  description = "TCP port opened on the demonstration instance."
  type        = number
  default     = 8000

  validation {
    condition     = var.app_port >= 1 && var.app_port <= 65535
    error_message = "app_port must be a TCP port between 1 and 65535."
  }
}
