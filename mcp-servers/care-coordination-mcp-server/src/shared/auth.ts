/**
 * OAuth 2.1 resource-server side: validates the per-user access token on every request (FR-023)
 * and turns it into a Principal. Tokens must be JWTs issued for this exact server (audience =
 * the server's public URL, RFC 8707), carry an expiry and a subject. No shared or admin keys exist.
 */
import { createRemoteJWKSet, jwtVerify, type JWTPayload, type JWTVerifyGetKey } from "jose";
import { OAuthError, OAuthErrorCode, type AuthInfo, type OAuthTokenVerifier } from "@modelcontextprotocol/server";
import type { AppConfig } from "./config.js";

export const SCOPES = {
  ehrRead: "ehr.read",
  schedulingRead: "scheduling.read",
  careRead: "care.read",
  carePropose: "care.propose",
  careApprove: "care.approve",
  auditRead: "audit.read"
} as const;

export type Scope = (typeof SCOPES)[keyof typeof SCOPES];

/** The authenticated end user a request acts for. The assistant can never do more than this user. */
export interface Principal {
  userId: string;
  clientId: string;
  scopes: ReadonlySet<string>;
}

export function hasScope(principal: Principal, scope: Scope): boolean {
  return principal.scopes.has(scope);
}

function scopesFromClaims(payload: JWTPayload): string[] {
  const scope = payload.scope;
  if (typeof scope === "string") return scope.split(" ").filter(Boolean);
  const scp = payload.scp;
  if (Array.isArray(scp)) return scp.filter((s): s is string => typeof s === "string");
  return [];
}

/** Builds a verifier that accepts only tokens whose audience is `audience` (this server's URL). */
export function createTokenVerifier(config: AppConfig, audience: URL): OAuthTokenVerifier {
  const algorithms = config.auth.jwksUrl ? ["RS256", "PS256", "ES256", "EdDSA"] : ["HS256"];
  const key: JWTVerifyGetKey | Uint8Array = config.auth.jwksUrl
    ? createRemoteJWKSet(new URL(config.auth.jwksUrl))
    : new TextEncoder().encode(config.auth.devHs256Secret);

  return {
    async verifyAccessToken(token: string): Promise<AuthInfo> {
      let payload: JWTPayload;
      try {
        const verified =
          key instanceof Uint8Array
            ? await jwtVerify(token, key, { issuer: config.auth.issuer, audience: audience.href, algorithms, requiredClaims: ["exp", "sub"] })
            : await jwtVerify(token, key, { issuer: config.auth.issuer, audience: audience.href, algorithms, requiredClaims: ["exp", "sub"] });
        payload = verified.payload;
      } catch {
        // Never echo the token or the library's internal reason back to the caller.
        throw new OAuthError(OAuthErrorCode.InvalidToken, "The access token is invalid, expired, or not issued for this server.");
      }
      const sub = payload.sub;
      if (!sub || !/^[A-Za-z0-9._@-]{1,128}$/.test(sub)) {
        throw new OAuthError(OAuthErrorCode.InvalidToken, "The access token has no valid subject.");
      }
      const clientId = typeof payload.client_id === "string" ? payload.client_id : typeof payload.azp === "string" ? payload.azp : "unknown-client";
      return {
        token,
        clientId,
        scopes: scopesFromClaims(payload),
        expiresAt: payload.exp,
        resource: audience,
        extra: { sub }
      };
    }
  };
}

export function principalFromAuthInfo(authInfo: AuthInfo | undefined): Principal {
  const sub = authInfo?.extra?.sub;
  if (!authInfo || typeof sub !== "string") {
    // Unreachable behind requireBearerAuth; fail closed if the server is ever wired without it.
    throw new Error("Unauthenticated request reached the MCP handler.");
  }
  return { userId: sub, clientId: authInfo.clientId, scopes: new Set(authInfo.scopes) };
}
