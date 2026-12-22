# invoice-extraction-service: non-functional tests

Locust load profiles checked against [`thresholds.yaml`](thresholds.yaml); every threshold names the NFR it verifies.

| Scenario | Thresholds | When |
|----------|------------|------|
| `health` | p95 ≤ 500 ms, errors ≤ 0.5% (NFR-12) | every deployment to pre-prod |
| `extract` | p95 ≤ 30 s (NFR-03), errors ≤ 0.5% (NFR-12) | before release; spends tokens (`live`) |

```bash
BASE_URL=https://... NFT_USERS=20 NFT_DURATION=5m ./gradlew :qe:nft:invoice-extraction-service:nftTest
```

Reports: `build/nft/<scenario>.html` and `_stats.csv`. Resilience (pod loss during load, NFR-12) is run with the same profile while a pod is deleted; see the ai-tester strategy guide.
