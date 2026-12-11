variable "aws_region" {
  description = "AWS region for the demonstration infrastructure."
  type        = string
  default     = "us-east-1"
}

variable "project_name" {
  description = "Prefix used in resource names and tags."
  type        = string
  default     = "cloudtaskops-demo"
}

variable "instance_type" {
  description = "EC2 instance type. t3.micro may be free-tier eligible for new accounts."
  type        = string
  default     = "t3.micro"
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
}

variable "allowed_app_cidr" {
  description = "Restrict application port access. Documentation-only placeholder by default."
  type        = string
  default     = "203.0.113.10/32"
}

variable "app_port" {
  description = "TCP port opened on the demonstration instance."
  type        = number
  default     = 8000
}
