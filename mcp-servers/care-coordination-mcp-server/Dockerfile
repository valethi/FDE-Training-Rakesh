# Care-Coordination MCP servers – local development container (AD-008).
# One process runs all three servers (EHR 3101, Scheduling 3102, Care Actions 3103) sharing the
# in-memory MOCK source systems. Fictional data only: never use with real PHI.
FROM node:22-slim AS build
WORKDIR /build
COPY package.json package-lock.json tsconfig.json ./
RUN npm ci --no-audit --no-fund
COPY src ./src
RUN npm run build && npm prune --omit=dev

FROM node:22-slim
ENV NODE_ENV=development \
    HOST=0.0.0.0 \
    ALLOWED_HOSTS=localhost,127.0.0.1 \
    EHR_PUBLIC_URL=http://127.0.0.1:3101/mcp \
    SCHEDULING_PUBLIC_URL=http://127.0.0.1:3102/mcp \
    CARE_ACTIONS_PUBLIC_URL=http://127.0.0.1:3103/mcp \
    AUDIT_LOG_DIR=/data/audit \
    ALLOW_MOCK_SYSTEMS=true
WORKDIR /app
COPY --from=build /build/package.json ./
COPY --from=build /build/node_modules ./node_modules
COPY --from=build /build/dist ./dist
RUN mkdir -p /data/audit && chown -R node:node /data
USER node
VOLUME ["/data"]
EXPOSE 3101 3102 3103
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
  CMD node -e "Promise.all([3101,3102,3103].map(p=>fetch('http://127.0.0.1:'+p+'/healthz').then(r=>{if(!r.ok)throw 1}))).then(()=>process.exit(0),()=>process.exit(1))"
ENTRYPOINT ["node", "dist/index.js"]
CMD ["all"]
