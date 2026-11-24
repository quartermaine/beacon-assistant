# Single Sign-On and Roles

## Single sign-on by plan

- **Free:** email and password sign-in only.
- **Team:** Google Workspace sign-in.
- **Enterprise:** SAML 2.0 and OIDC with any compliant identity provider. Okta, Microsoft Entra ID and OneLogin are tested and documented.

### Enforcing SSO

On Enterprise, an owner can turn on **Enforce SSO**. Members then cannot sign in with a password, and API keys keep working as before.

### Just-in-time provisioning

With SAML or OIDC, users who sign in for the first time are created automatically with the default role, **Viewer**. An admin can change the default role.

## Roles

| Role | Can |
|---|---|
| Owner | Everything, including billing and deleting the workspace |
| Admin | Manage members, API keys, webhooks and alerts |
| Member | Create dashboards and alerts, query data |
| Viewer | View dashboards only |

A workspace must always have at least one Owner.
