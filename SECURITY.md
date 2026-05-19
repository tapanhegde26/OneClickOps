# Security Policy

## Supported Versions

| Version | Supported          |
| ------- | ------------------ |
| 2.x.x   | :white_check_mark: |
| 1.x.x   | :x:                |

## Reporting a Vulnerability

We take security seriously. If you discover a security vulnerability within OneClickOps, please follow these steps:

### Do NOT

- Open a public GitHub issue
- Disclose the vulnerability publicly before it's fixed
- Exploit the vulnerability beyond what's necessary to demonstrate it

### Do

1. **Email us** at security@example.com (replace with your actual security contact)
2. **Include details**:
   - Description of the vulnerability
   - Steps to reproduce
   - Potential impact
   - Suggested fix (if any)

### What to Expect

- **Acknowledgment**: Within 48 hours
- **Initial Assessment**: Within 1 week
- **Resolution Timeline**: Depends on severity
  - Critical: 24-48 hours
  - High: 1 week
  - Medium: 2 weeks
  - Low: Next release

## Security Best Practices

When using OneClickOps, follow these security guidelines:

### Credential Management

1. **Never commit credentials** to version control
2. **Use HashiCorp Vault** for production deployments
3. **Rotate credentials** regularly
4. **Use least-privilege** IAM policies

### Network Security

1. **Don't expose** the API publicly without authentication
2. **Use HTTPS** in production
3. **Configure CORS** properly
4. **Enable rate limiting**

### Cloud Provider Security

#### AWS
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "eks:*",
        "ec2:*",
        "rds:*"
      ],
      "Resource": "*",
      "Condition": {
        "StringEquals": {
          "aws:RequestedRegion": ["us-east-1", "us-west-2"]
        }
      }
    }
  ]
}
```

#### Azure
- Use Service Principals with limited scope
- Enable Azure AD authentication
- Use Managed Identities where possible

#### GCP
- Use Service Accounts with minimal permissions
- Enable VPC Service Controls
- Use Workload Identity for GKE

### Application Security

1. **Change default passwords** immediately
2. **Set strong JWT secrets** (minimum 256 bits)
3. **Enable audit logging**
4. **Review access logs** regularly

## Security Features

OneClickOps includes several security features:

- **JWT Authentication**: Secure token-based auth
- **RBAC**: Role-based access control
- **Rate Limiting**: Prevent abuse
- **Input Validation**: Pydantic models
- **Audit Logging**: Track all operations
- **Secret Management**: Vault integration

## Acknowledgments

We appreciate security researchers who help keep OneClickOps secure. Contributors will be acknowledged here (with permission).
