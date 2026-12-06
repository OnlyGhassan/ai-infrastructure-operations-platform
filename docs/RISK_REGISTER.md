# Infrastructure Risk Register

Assessment date: 2026-12-06

Qualitative assessment:
Likelihood and impact are engineering estimates for this lab.
Ratings are not derived from an enterprise risk assessment.

| ID | Risk | Likelihood | Impact | Existing mitigation | Residual risk | Status |
|---|---|---|---|---|---|---|
| R-01 | Single-node Kubernetes failure | Medium | High | Versioned manifests, backups | No node-level HA | Open |
| R-02 | PostgreSQL instance failure | Medium | High | StatefulSet, PVC, tested backup restore | Single database replica | Open |
| R-03 | Host or disk loss | Low | High | Backup outside cluster | Backup remains on same physical laptop | Open |
| R-04 | Vulnerable inference image packages | Medium | High | Trivy assessment, non-root execution, restricted capabilities | Deployed image retains 86 high/critical findings | Open |
| R-05 | PostgreSQL image vulnerabilities | Medium | High | Internal Service, restricted database role, Trivy assessment | 127 high/critical findings | Open |
| R-06 | Writable filesystem or incomplete security context | Medium | Medium | API hardening, kube-state-metrics remediation | Seven high configuration findings remain | Open |
| R-07 | Kubelet TLS certificate verification disabled | Medium | Medium | Isolated local cluster | Metrics Server connection verification weakened | Open |
| R-08 | Unauthorized inference API access | Medium | High | Internal ClusterIP, localhost port forwarding | No application authentication or verified network isolation | Open |
| R-09 | Monitoring history loss | Medium | Medium | Dashboard provisioning, exported evidence | Temporary Prometheus storage | Open |
| R-10 | Grafana storage exhaustion | Low | Medium | 2 GiB storage limit, automatic plugin installation disabled | Future storage growth remains possible | Mitigated |
| R-11 | Faulty application rollout | Medium | High | Readiness probes, rolling update, verified rollback | Other failure types remain untested | Mitigated |
| R-12 | Backup file disclosure | Low | High | Backup directory 700, archives 600, Git exclusion | No independent backup encryption verified | Mitigated |
| R-13 | Insufficient model reliability | Medium | High | Held-out evaluation, model versioning | Synthetic data, uncalibrated scores, missed failures | Open |
| R-14 | Credential compromise | Medium | High | Generated credentials, RBAC, token automount disabled | No external secret manager or automated rotation | Open |
| R-15 | Host resource saturation | Medium | Medium | Requests, limits, bounded HPA and load tests | Maximum sustainable capacity not established | Open |
| R-16 | Untested monitoring image vulnerabilities | Medium | Medium | Versioned monitoring images, partial hardening | Monitoring images not included in image scan scope | Open |

## Vulnerability remediation decision

Original deployed inference image:
- 387 package-level findings.
- 84 high and 2 critical.

Patched inference candidate:
- 376 findings.
- 78 high and 2 critical.
- Model deserialization and dependency checks passed.
- Full integration regression testing not performed.
- Candidate not deployed.

PostgreSQL image:
- 622 findings.
- 123 high and 4 critical.
- Image unchanged.
- Go binary findings require separate upstream image or binary remediation.

Configuration:
- Total findings reduced from 32 to 31.
- High findings reduced from 8 to 7.
- kube-state-metrics read-only root filesystem deployed.
- Monitoring functionality verified afterward.

Critical and other unresolved findings remain open.
Reported severities do not establish exploitability.
Multiple package findings may reference the same CVE.

## Remediation priorities

1. Before any external deployment, review all remaining critical
   findings against vendor advisories and actual exposure.
2. Fully regression-test the patched inference candidate.
3. Assess a supported patched PostgreSQL image.
4. Complete monitoring image scanning and configuration hardening.
5. Implement authentication, network isolation and verified TLS.
6. Introduce independent encrypted backups and restore testing.

The remaining risks are documented for this isolated learning lab.
This is not production security approval or compliance certification.
