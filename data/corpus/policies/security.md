# Information Security Policy

## Passwords and MFA

Passwords must be at least 14 characters. Multi-factor authentication is mandatory for all company systems. Passwords are rotated only on suspected compromise, not on a schedule.

## Data classification

Data is classed as Public, Internal, Confidential or Restricted. Customer site maps are Restricted and may only be stored in the encrypted customer-data bucket.

## Incident reporting

Suspected security incidents must be reported to security@halcyon.example within 4 hours of discovery. The security team acknowledges within 1 hour during business hours.

## Access control

Production access is granted on a least-privilege basis and reviewed every quarter by the security team. Access is revoked on the employee's last working day by 18:00. Shared accounts are prohibited, with the single exception of the break-glass emergency account, whose use triggers an automatic alert.

## Encryption

Laptops must use full-disk encryption. Data in transit must use TLS 1.2 or higher. Secrets must be stored in the company vault; they must never be committed to a repository. The vault rotates database credentials every 90 days.

## Vulnerability handling

Critical vulnerabilities must be patched within 7 days. High-severity vulnerabilities must be patched within 30 days. External penetration tests are carried out once per year, and the summary is shared with customers on request.

## Remote devices

Robots in the field connect through a customer-isolated VPN tunnel. Remote diagnostics sessions are recorded and the recordings are stored for 180 days.

---
Halcyon Robotics Internal. Confidential, do not distribute outside the company. Questions: docs@halcyon.example
