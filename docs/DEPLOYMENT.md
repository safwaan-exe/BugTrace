# Static deployment

Run `npm ci`, `npm run typecheck`, `npm test`, and `npm run build` at the repository
root. Publish only `apps/web/out` using any static host with directory index
routing. No server runtime, paid backend, database or model hosting is needed.
For GitHub Pages under a repository subpath, configure Next.js basePath before
building; the default build assumes a root domain/subdomain. Hosting quota and
custom-domain costs depend on the provider. No deployment has been performed.

All public routes are exported. Arbitrary local run IDs use the query route
`/runs/?id=...`; only `/runs/sample/` is a prebuilt dynamic segment. A local
backend cannot be included in the static export. Avoid dynamic API routes in the
frontend; all execution requests target the explicitly connected loopback engine.

Configure BUGTRACE_ORIGINS with the exact deployed origin, then start the engine
on 127.0.0.1:8000. Users connect with an explicit handshake. Browsers may block
HTTPS-to-loopback requests or require local-network permission. The safe
alternative is the local frontend, not disabling security controls or exposing
the engine. No secrets are bundled in the export.
