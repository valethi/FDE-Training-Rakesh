/**
 * HTTP wiring for the three servers (Streamable HTTP, stateless JSON, one McpServer per request).
 *
 * Per server:
 *   POST/GET /mcp                                   MCP endpoint, bearer token required (FR-023)
 *   GET  /.well-known/oauth-protected-resource/mcp  RFC 9728 metadata, so clients can find the IdP
 *   GET  /audit                                     audit query, scope audit.read (FR-031)
 *   GET  /healthz                                   liveness, no data
 * Care Actions only:
 *   GET  /approvals?status=pending                  approval queue, scope care.approve
 *   GET  /approvals/:id
 *   POST /approvals/:id/decision {decision, reason} approve / reject (FR-014, FR-015)
 */
import type { Server as HttpServer } from "node:http";
import { createMcpExpressApp, getOAuthProtectedResourceMetadataUrl, mcpAuthMetadataRouter, requireBearerAuth } from "@modelcontextprotocol/express";
import { toNodeHandler } from "@modelcontextprotocol/node";
import { createMcpHandler, type McpServer } from "@modelcontextprotocol/server";
import express, { type Express, type NextFunction, type Request, type Response } from "express";
import * as z from "zod/v4";
import { AuditLog } from "./shared/audit.js";
import { createTokenVerifier, principalFromAuthInfo, SCOPES, type Scope } from "./shared/auth.js";
import type { AppConfig, ServerName } from "./shared/config.js";
import { ToolError } from "./shared/errors.js";
import { DevTokenVault } from "./shared/vault.js";
import { RateLimiter, type RequestScope } from "./shared/tooling.js";
import { createCareActionsServer } from "./servers/care-actions.js";
import { createEhrServer } from "./servers/ehr.js";
import { createSchedulingServer } from "./servers/scheduling.js";
import { createMockSourceSystems, type MockSourceSystems } from "./systems/mock.js";
import type { Deps } from "./systems/patients.js";
import { decideProposal, PROPOSAL_STATUSES, ProposalStore } from "./systems/proposals.js";
import type { RetryPolicy } from "./shared/resilience.js";

export const SERVER_NAMES: readonly ServerName[] = ["ehr", "scheduling", "care-actions"];

const BASE_SCOPE: Record<ServerName, Scope> = { ehr: SCOPES.ehrRead, scheduling: SCOPES.schedulingRead, "care-actions": SCOPES.careRead };
const SUPPORTED_SCOPES: Record<ServerName, Scope[]> = {
  ehr: [SCOPES.ehrRead, SCOPES.auditRead],
  scheduling: [SCOPES.schedulingRead, SCOPES.auditRead],
  "care-actions": [SCOPES.careRead, SCOPES.carePropose, SCOPES.careApprove, SCOPES.auditRead]
};

export interface Runtime {
  config: AppConfig;
  deps: Deps;
  vault: DevTokenVault;
  systems: MockSourceSystems;
  audits: Record<ServerName, AuditLog>;
  rateLimiters: Record<ServerName, RateLimiter>;
  proposals: ProposalStore;
}

export function createRuntime(config: AppConfig, options: { retryPolicy?: RetryPolicy } = {}): Runtime {
  if (!config.allowMockSystems) {
    throw new Error("No production source-system adapters are configured. Implement EhrSystem/SchedulingSystem/ReferralSystem for the real APIs (see src/systems/types.ts), or set ALLOW_MOCK_SYSTEMS=true for a non-PHI demo.");
  }
  const vault = new DevTokenVault();
  const systems = createMockSourceSystems(vault);
  systems.faults.loadFromEnv(process.env.MOCK_FAULTS);
  const audits = Object.fromEntries(SERVER_NAMES.map(n => [n, new AuditLog(n, config.auditLogDir)])) as Record<ServerName, AuditLog>;
  const rateLimiters = Object.fromEntries(SERVER_NAMES.map(n => [n, new RateLimiter(config.rateLimitPerMinute)])) as Record<ServerName, RateLimiter>;
  return { config, vault, systems, audits, rateLimiters, proposals: new ProposalStore(), deps: { config, vault, systems, retryPolicy: options.retryPolicy } };
}

function httpStatusFor(error: unknown): number {
  if (!(error instanceof ToolError)) return 500;
  return { not_found: 404, conflict: 409, access_denied: 403, forbidden_scope: 403, invalid_input: 400, rate_limited: 429, source_unavailable: 503 }[error.code];
}

function sendError(res: Response, error: unknown): void {
  const status = httpStatusFor(error);
  res.status(status).json({ error: error instanceof ToolError ? error.code : "internal_error", message: error instanceof ToolError ? error.message : "Internal error." });
}

const PROBLEM_TITLES: Record<number, string> = {
  400: "Bad Request", 401: "Unauthorized", 403: "Forbidden", 404: "Not Found", 405: "Method Not Allowed", 409: "Conflict",
  429: "Too Many Requests", 500: "Internal Server Error", 503: "Service Unavailable"
};

/**
 * RFC 9457 problem details for every JSON error this app sends (AD-009): approval and audit API errors
 * ({error, message}), bearer-auth failures from the SDK ({error, error_description}, the WWW-Authenticate
 * challenge header is kept) and host-validation refusals (JSON-RPC style). The MCP endpoint's own
 * JSON-RPC responses are written by the SDK handler directly and are not affected.
 */
export function problemDetails(req: Request, res: Response, next: NextFunction): void {
  const json = res.json.bind(res);
  res.json = (body?: unknown) => {
    if (res.statusCode >= 400 && body && typeof body === "object" && "error" in body) {
      const b = body as { error: unknown; message?: string; error_description?: string };
      const code = typeof b.error === "string" ? b.error : res.statusCode === 403 ? "host_not_allowed" : "error";
      const detail = b.message ?? b.error_description ?? (typeof b.error === "object" && b.error && "message" in b.error ? String((b.error as { message: unknown }).message) : undefined);
      res.type("application/problem+json");
      return json({ type: "about:blank", title: PROBLEM_TITLES[res.statusCode] ?? "Error", status: res.statusCode, code, ...(detail ? { detail } : {}), instance: req.originalUrl.split("?")[0] });
    }
    return json(body);
  };
  next();
}

function noStore(_req: Request, res: Response, next: NextFunction): void {
  // Responses can carry PHI: never cache them, never let a browser sniff them.
  res.setHeader("Cache-Control", "no-store");
  res.setHeader("X-Content-Type-Options", "nosniff");
  res.setHeader("Referrer-Policy", "no-referrer");
  next();
}

export function buildApp(name: ServerName, rt: Runtime): Express {
  const { config } = rt;
  const publicUrl = config.publicUrls[name];
  const app = express();
  app.disable("x-powered-by");
  // Installed before the SDK's host-validation and JSON middleware so their refusals are problem details too.
  app.use(problemDetails);
  app.use(createMcpExpressApp(config.allowedHosts ? { host: config.host, allowedHosts: config.allowedHosts } : { host: config.host }));
  app.use(noStore);

  app.use(
    mcpAuthMetadataRouter({
      oauthMetadata: {
        issuer: config.auth.issuer,
        authorization_endpoint: config.auth.authorizationEndpoint,
        token_endpoint: config.auth.tokenEndpoint,
        response_types_supported: ["code"],
        grant_types_supported: ["authorization_code", "refresh_token"],
        code_challenge_methods_supported: ["S256"]
      },
      resourceServerUrl: publicUrl,
      scopesSupported: SUPPORTED_SCOPES[name],
      resourceName: `${name}-mcp-server`
    })
  );

  const verifier = createTokenVerifier(config, publicUrl);
  const resourceMetadataUrl = getOAuthProtectedResourceMetadataUrl(publicUrl);
  const requireAuth = (scopes: Scope[]) => requireBearerAuth({ verifier, requiredScopes: scopes, expectedResource: publicUrl, resourceMetadataUrl });

  const scopeFor = (authInfo: Parameters<typeof principalFromAuthInfo>[0]): RequestScope => ({
    server: name,
    principal: principalFromAuthInfo(authInfo),
    audit: rt.audits[name],
    rateLimiter: rt.rateLimiters[name]
  });

  const factory = ({ authInfo }: { authInfo?: Parameters<typeof principalFromAuthInfo>[0] }): McpServer => {
    const scope = scopeFor(authInfo);
    if (name === "ehr") return createEhrServer(scope, rt.deps);
    if (name === "scheduling") return createSchedulingServer(scope, rt.deps);
    return createCareActionsServer(scope, rt.deps, rt.proposals);
  };

  const nodeHandler = toNodeHandler(
    createMcpHandler(factory, {
      onerror: error => console.error(JSON.stringify({ ts: new Date().toISOString(), level: "error", server: name, event: "mcp_handler_error", error: error.message }))
    })
  );
  app.all(publicUrl.pathname, requireAuth([BASE_SCOPE[name]]), (req, res) => void nodeHandler(req, res, req.body));

  app.get("/healthz", (_req, res) => {
    res.json({ status: "ok" });
  });

  const AuditQuery = z.strictObject({
    user: z.string().max(128).optional(),
    patient_id: z.string().max(32).optional(),
    action: z.string().max(80).optional(),
    from: z.string().max(40).optional(),
    to: z.string().max(40).optional(),
    limit: z.coerce.number().int().min(1).max(1000).optional()
  });
  app.get("/audit", requireAuth([SCOPES.auditRead]), (req, res) => {
    const parsed = AuditQuery.safeParse(req.query);
    if (!parsed.success) return void res.status(400).json({ error: "invalid_input", message: parsed.error.message });
    const reader = principalFromAuthInfo(req.auth);
    rt.audits[name].append({ server: name, user: reader.userId, client_id: reader.clientId, action: "audit.query", inputs: parsed.data, status: "success", result_summary: "audit queried" });
    res.json({ records: rt.audits[name].query(parsed.data), chain_intact: rt.audits[name].verifyChain() === undefined });
  });

  if (name === "care-actions") {
    const approverOnly = requireAuth([SCOPES.careApprove]);
    const StatusQuery = z.strictObject({ status: z.enum(PROPOSAL_STATUSES).optional(), patient_id: z.string().max(32).optional() });
    const Decision = z.strictObject({ decision: z.enum(["approve", "reject"]), reason: z.string().max(500).optional() });

    app.get("/approvals", approverOnly, (req, res) => {
      const parsed = StatusQuery.safeParse(req.query);
      if (!parsed.success) return void res.status(400).json({ error: "invalid_input", message: parsed.error.message });
      res.json({ proposals: rt.proposals.list({ status: parsed.data.status ?? "pending", patient_id: parsed.data.patient_id }) });
    });

    app.get("/approvals/:id", approverOnly, (req, res) => {
      const proposal = rt.proposals.get(String(req.params.id));
      if (!proposal) return void res.status(404).json({ error: "not_found", message: "No such proposal." });
      res.json(proposal);
    });

    app.post("/approvals/:id/decision", approverOnly, async (req, res) => {
      const parsed = Decision.safeParse(req.body);
      if (!parsed.success) return void res.status(400).json({ error: "invalid_input", message: "Body must be {decision: 'approve'|'reject', reason?: string}; a reason is required to reject." });
      const approver = principalFromAuthInfo(req.auth);
      try {
        const proposal = await decideProposal(rt.deps, rt.proposals, rt.audits["care-actions"], config.approvalAllowSelf, { proposalId: String(req.params.id), approver: approver.userId, decision: parsed.data.decision, reason: parsed.data.reason });
        res.json(proposal);
      } catch (error) {
        sendError(res, error);
      }
    });
  }

  return app;
}

export async function listen(name: ServerName, rt: Runtime, port = rt.config.ports[name]): Promise<HttpServer> {
  const app = buildApp(name, rt);
  return new Promise((resolve, reject) => {
    const server = app.listen(port, rt.config.host, error => (error ? reject(error) : resolve(server)));
  });
}
