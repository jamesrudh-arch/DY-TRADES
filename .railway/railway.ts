// .railway/railway.ts — Railway Infrastructure as Code (replaces deprecated
// Config as Code). Railway deprecated railway.toml / railway.json: existing
// files keep working for legacy services but stop being read on 2027-01-01
// (hard cutoff), and new services cannot opt into Config as Code.
//
// This file mirrors the settings that railway.toml carried for the dy-trades
// service:
//   - Dockerfile build (builderDOCKERFILE, root Dockerfile)
//   - Direct startup: the Dockerfile CMD (`python -m nexus_ai.server`) is the
//     start command. No startCommand/start override is declared — the
//     container starts the application directly, binds NEXUS_BIND_HOST=0.0.0.0
//     via image ENV, and lets Railway inject $PORT. No proxy sidecar.
//   - Explicit migration pre-deploy: `python -m nexus_ai.migrations`
//     (fails closed; blocks the deploy on error).
//   - Readiness healthcheck: /api/ready (not liveness — traffic is routed
//     only when database + migrations + outbox + durable sessions pass).
//   - Restart policy: railway.toml set on_failure with max 10 retries, which
//     IS Railway's default (on failure, max 10 retries). The default is
//     preserved by leaving the field unset — declaring an identical explicit
//     value makes `railway config plan` report a permanent no-op drift every
//     run, and Railway stores the default as null. To change restart policy
//     (e.g. ALWAYS), declare `deploy: { restartPolicyType: "ALWAYS", restartPolicyMaxRetries: 10 }` deliberately.
//   - Healthcheck interval/retries: railway.toml carried healthcheckInterval = 30
//     and healthcheckRetries = 3. Those keys are not real Railway settings
//     (the Config-as-Code reference documents only healthcheckPath /
//     healthcheckTimeout / builder / startCommand / preDeployCommand /
//     restartPolicyType / restartPolicyMaxRetries / cronSchedule) — they were
//     ignored before and are gone now.
//   - /data volume: dy-trades-paper-data mounted at /data. It is the pending-write
//     outbox queue only (the durable ledger is Supabase Postgres). Size/region
//     are NOT restated from unknown values — the existing volume keeps its
//     configuration. Run `railway config pull` / `plan` before any apply to
//     import them. The volume must NOT be resized or recreated by this file.
//
// Server-side env requirements (owner-set, in the Railway dashboard, never in
// source): SUPABASE_DB_URL, DY_OWNER_EMAIL, DY_OWNER_PASSWORD_HASH,
// DY_SETUP_TOKEN. See docs/35_production_deployment.md §2. They are ignored
// below so IaC leaves their values alone and does not own them. NEXUS_ENV=
// production, NEXUS_BIND_HOST=0.0.0.0 and NEXUS_DB=/data/nexus_paper.db are
// image ENV (baked in the Dockerfile). PORT is injected by Railway — do not
// declare it.
//
// Single-replica deployment. The SQLite outbox + volume architecture is NOT
// horizontally scalable: a volume holds one local filesystem, and two
// replicas would race the same queue file. Do NOT raise replicas or add
// regions; horizontal scaling requires replacing the SQLite volume (out of
// scope) — see docs/35_production_deployment.md.
import { defineRailway, project, service, volume } from "railway/iac";

export default defineRailway(() => {
  const data = volume("dy-trades-paper-data");

  const web = service("dy-trades", {
    build: {
      builder: "DOCKERFILE",
      dockerfilePath: "Dockerfile",
    },
    deploy: {
      preDeployCommand: ["python", "-m", "nexus_ai.migrations"],
      healthcheckPath: "/api/ready",
      healthcheckTimeout: 100,
    },
    // Single replica — SQLite + volume do not survive horizontal scaling.
    replicas: 1,
    volumeMounts: {
      "/data": data,
    },
  });

  return project("dy-trades", {
    variables: {
      // Owner-managed secrets in the Railway dashboard — never in source.
      // IaC ignores (does not read/write) these keys.
      ignore: [
        "SUPABASE_DB_URL",
        "DY_OWNER_EMAIL",
        "DY_OWNER_PASSWORD_HASH",
        "DY_SETUP_TOKEN",
      ],
    },
    resources: [web, data],
  });
});
