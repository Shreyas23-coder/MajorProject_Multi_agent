---
topic: identity_and_access_management
subjects: [Cybersecurity, Cloud Computing, Information Systems]
modules: [Security Fundamentals, Cloud Security, Enterprise Architecture]
tags: [IAM, authentication, authorization, RBAC, MFA, access-control]
last_reviewed: 2026-10-09

---

## What it is in industry

Identity and Access Management (IAM) is a framework of policies, processes, and technologies that organizations use to make sure the right people and systems can access the right resources at the right time.

In simple terms, IAM answers two core questions for every system:

1. **Who are you?** — This is called **authentication**. It verifies a user's identity, typically through passwords, biometrics, or security tokens.
2. **What are you allowed to do?** — This is called **authorization**. It determines which files, applications, or data a verified user is permitted to access.

In modern industry, IAM is critical because organizations operate across cloud platforms, remote work environments, and third-party integrations. A single company may have thousands of employees, contractors, and automated services that all need controlled access to sensitive systems. Without IAM, organizations face serious risks such as data breaches, unauthorized access, and regulatory penalties.

According to NIST Special Publication 800-63, digital identity management is foundational to securing government and enterprise systems, and it establishes guidelines for how identities should be verified and how access should be granted based on risk levels.

## How it works in a real system

A typical IAM workflow in an enterprise system follows these steps:

1. **Identity Creation** — When a new employee joins, the IT team creates a digital identity for them in a central directory (such as Microsoft Entra ID or AWS IAM). This identity stores attributes like the user's name, department, and job role.

2. **Authentication** — When the user tries to log in, the system verifies their identity. Most organizations now require **Multi-Factor Authentication (MFA)**, which means the user must provide at least two forms of proof. For example, a password (something you know) plus a code from a mobile app (something you have).

3. **Authorization** — After the user is authenticated, the system checks their permissions. Most organizations use **Role-Based Access Control (RBAC)**. In RBAC, permissions are assigned to roles (e.g., "Finance Analyst," "Developer") rather than to individual users. The user inherits the permissions of their assigned role.

4. **Access Enforcement** — The system enforces the **principle of least privilege**, meaning the user receives only the minimum access needed to perform their job. A marketing intern, for example, would not have access to the company's financial database.

5. **Session Monitoring and Logging** — The IAM system tracks what the user does during their session. Login times, accessed resources, and failed attempts are logged for security auditing.

6. **Identity Lifecycle Management** — When an employee changes roles or leaves the company, their access is updated or revoked. This process is called **deprovisioning**, and it is essential to prevent former employees from retaining access to company systems.

Modern IAM systems also support **Single Sign-On (SSO)**, which allows a user to log in once and gain access to multiple applications without re-entering credentials. SSO typically relies on protocols such as **SAML 2.0** or **OpenID Connect (OIDC)**.

## Real-world examples

**Amazon Web Services (AWS):**
AWS provides a service called AWS IAM that lets organizations manage users, groups, roles, and permissions across all AWS cloud resources. Administrators write JSON-based policies to define exactly which actions a user or service can perform on specific resources. AWS IAM is used by millions of organizations to secure their cloud infrastructure.

**Microsoft:**
Microsoft Entra ID (formerly Azure Active Directory) is one of the most widely used enterprise identity platforms. It provides SSO, MFA, conditional access policies, and identity governance for organizations using Microsoft 365, Azure, and thousands of third-party SaaS applications.

**Google Cloud:**
Google Cloud IAM allows organizations to manage access to Google Cloud resources at a granular level. Permissions are tied to predefined or custom roles, and administrators can control access at the organization, folder, project, or individual resource level.

## Tools and technologies

- **AWS IAM** — The native identity and access management service for Amazon Web Services. It controls who can access AWS resources and what actions they can perform.
- **Microsoft Entra ID** — A cloud-based identity and access management platform from Microsoft. It supports SSO, MFA, and conditional access for enterprise applications.
- **Google Cloud IAM** — Google's access management service for controlling permissions across Google Cloud Platform resources.
- **Okta** — A widely used third-party identity platform that provides SSO, MFA, and user lifecycle management across multiple cloud and on-premises applications.
- **SAML 2.0** — A standard protocol used for exchanging authentication and authorization data between an identity provider and a service provider. Commonly used for enterprise SSO.
- **OpenID Connect (OIDC)** — An authentication protocol built on top of OAuth 2.0. It is widely used for modern web and mobile application login flows.
- **OAuth 2.0** — An authorization framework that allows third-party applications to access resources on behalf of a user without exposing the user's credentials.

## Case study

**Microsoft Entra ID at enterprise scale:**
Microsoft reports that Entra ID handles over 1.4 billion authentication requests per day across more than 500 million active identities. Organizations use Entra ID's conditional access policies to evaluate risk signals (such as unusual login location or device compliance) in real time before granting access. This means that even if a user enters the correct password, the system can block or challenge the login if the context appears suspicious. This real-time, risk-based approach is a standard practice in large enterprises to reduce the impact of stolen credentials.

## Common problems in practice

- **Over-provisioned access** — Users are often granted more permissions than they need, especially when they change roles within a company. This increases the attack surface if their account is compromised.
- **Stale or orphaned accounts** — When employees leave an organization, their accounts are sometimes not deactivated promptly. These dormant accounts can be exploited by attackers.
- **Password fatigue** — When employees must manage many different passwords across multiple systems, they tend to reuse weak passwords, which increases vulnerability to credential-stuffing attacks.
- **Complex policy management** — In large organizations with thousands of roles and resources, managing IAM policies becomes difficult. Misconfigured policies are a common cause of accidental data exposure, especially in cloud environments.
- **Shadow IT** — Employees sometimes sign up for third-party tools using their corporate identity without IT approval, creating unmanaged access points that bypass the organization's IAM controls.

## Career roles that use this

- **IAM Engineer** — Designs, implements, and maintains IAM solutions such as SSO, MFA, and RBAC systems across an organization's infrastructure.
- **Cloud Security Engineer** — Configures and audits IAM policies in cloud platforms like AWS, Azure, and Google Cloud to ensure least-privilege access.
- **Security Analyst** — Monitors IAM logs and alerts to detect suspicious login activity, unauthorized access attempts, and policy violations.
- **Identity Architect** — Plans the overall identity strategy for large organizations, including integration of on-premises directories with cloud identity providers and selection of IAM protocols.

## Project idea for students

**Build a Role-Based Access Control (RBAC) Web Application**

Create a simple web application that demonstrates how RBAC works in practice. Use a framework such as Node.js or Python Flask and implement the following:

1. Create three user roles: Admin, Editor, and Viewer.
2. Set up a login page with basic authentication (username and password).
3. After login, display a dashboard where each role sees different content and has different permissions. For example, Admins can delete records, Editors can create and edit records, and Viewers can only read records.
4. Add a simple audit log that records each user's actions.

This project helps students understand the core IAM concepts of authentication, authorization, role assignment, and least privilege in a hands-on way.

## Sources

* NIST — Digital Identity Guidelines (SP 800-63-4) — https://pages.nist.gov/800-63-4/ — Reviewed: 2026-10-09
* AWS — AWS Identity and Access Management (IAM) Documentation — https://docs.aws.amazon.com/iam/ — Reviewed: 2026-10-09
* Microsoft — Microsoft Entra ID Documentation — https://learn.microsoft.com/en-us/entra/identity/ — Reviewed: 2026-10-09
* Google Cloud — Identity and Access Management (IAM) Documentation — https://cloud.google.com/iam/docs — Reviewed: 2026-10-09
* OWASP — Authentication Cheat Sheet — https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html — Reviewed: 2026-10-09