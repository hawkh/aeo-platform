output "vpc_id" {
  description = "ID of the VPC"
  value       = aws_vpc.main.id
}

output "public_subnet_id" {
  description = "ID of the public subnet"
  value       = aws_subnet.public.id
}

output "rds_endpoint" {
  description = "PostgreSQL RDS endpoint"
  value       = aws_db_instance.postgres.endpoint
  sensitive   = true
}

output "redis_endpoint" {
  description = "Redis cluster endpoint"
  value       = aws_elasticache_cluster.redis.cache_nodes.0.address
}

output "s3_logs_bucket" {
  description = "S3 bucket for audit logs"
  value       = aws_s3_bucket.aeo_logs.id
}

output "api_security_group_id" {
  description = "Security group ID for API service"
  value       = aws_security_group.api.id
}
