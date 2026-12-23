# EagleBytes Production Deployment Checklist

**Status:** NOT AUTHORIZED

## Production gates

- [ ] Separate explicit Production deployment authorization.
- [ ] Preview deployment and smoke tests accepted.
- [ ] Preview database/storage/tracking isolation verified.
- [ ] Exact Production candidate diff reviewed.
- [ ] Production branch `main` mapping confirmed.
- [ ] Production environment variables reviewed privately.
- [ ] Production database/storage compatibility and backup/rollback reviewed.
- [ ] SEO route/metadata/sitemap/robots/llms checks pass.
- [ ] Analytics consent/container and PII controls reviewed.
- [ ] Production promotion is not performed as part of Preview verification.
- [ ] Database readiness and failed-state API behavior are included in candidate validation.
- [ ] No exact secret or connection string is included in source/reports.

No Production database/storage change or promotion is authorized by the Preview execution.
