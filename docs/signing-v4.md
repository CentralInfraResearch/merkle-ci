# CIC commit-signature v4

This repository adopts the CIC `cic-tree-manifest/v4` commit-signing method from
`CentralInfraCore/base-repo@7297d5f58e3ad36bfdaee5cd8f12a1d923db93bd`.
The corresponding source and implementation SHA-256 values, adaptations, and
MIT license are recorded in `tools/signing-v4/source-provenance.json`.

Each v4 signature binds the Git tree, author name and email, committer name and
email, normalized commit-message digest, Git object format, and the signer's
public-key identity. It does **not** bind parent commit IDs. Rewriting history
can therefore change ancestry without changing the signed payload; the
pre-push and CI range checks enforce which commits are introduced, while the
signature itself does not attest ancestry.

The managed local hooks require Vault-backed v4 signing at commit creation,
check the effective hook implementations, and fail closed before a push if any
introduced commit cannot be determined and verified. GitHub CI independently
checks the exact repository and event commit range using the pinned Research
Core verifier and trust bundle, without Vault signing permission.

The embedded developer certificate is valid through 2026-12-31. Trust-bundle
rotation is required before expiry. GitHub server-side ruleset enforcement is
not enabled by this change; the ruleset proposal is inactive pending separate
owner approval. Repository CI alone is not an immutable enforcement boundary
unless the organization requires the trusted workflow externally.

The copied CIC base-repo tools are MIT-licensed; see `LICENSES/MIT.txt` and
the provenance manifest. Topic research content retains its existing license.
