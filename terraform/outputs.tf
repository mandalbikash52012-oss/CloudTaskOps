output "vpc_id" {
  description = "ID of the demonstration VPC."
  value       = aws_vpc.demo.id
}

output "subnet_id" {
  description = "ID of the public subnet."
  value       = aws_subnet.public.id
}

output "security_group_id" {
  description = "ID of the restricted security group."
  value       = aws_security_group.demo.id
}

output "instance_public_ip" {
  description = "Public IP assigned to the demonstration EC2 instance (only after apply)."
  value       = aws_instance.demo.public_ip
}

output "ssh_example" {
  description = "Example SSH command using the key pair you provided."
  value       = "ssh -i ~/.ssh/${var.key_pair_name}.pem ec2-user@${aws_instance.demo.public_ip}"
}
