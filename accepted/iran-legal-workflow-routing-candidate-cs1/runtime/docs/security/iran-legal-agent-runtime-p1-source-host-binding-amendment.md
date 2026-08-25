# RC1 P1 Source-Host Binding Amendment 1

Status: bounded corrective patch after the single independent review

## Purpose

This amendment supersedes the earlier RC1 runtime package for source-retrieval use. It closes `DEF-014`: a request selected by one source adapter could previously target a different deployment-allowlisted official host. That cross-family request could make retrieved bytes appear under the wrong source identity.

## Corrected invariant

For every retrieval, the selected `SOURCE-ID`, its protected registry `official_url` hostname, the initial request hostname, and every redirect hostname must agree exactly. The global deployment allowlist remains a second required control; it cannot substitute for adapter identity binding.

An adapter with no valid registered HTTPS official URL fails closed as `SOURCE_ADAPTER_HOST_UNVERIFIED`. A request or redirect with a different host fails closed as `SOURCE_ADAPTER_HOST_MISMATCH`. Existing HTTPS, DNS/IP, redirect-count, timeout, response-size, credential-free, immutable-snapshot, and Citator gates remain in effect.

## Scope and non-claims

The correction changes only the runtime source-retrieval boundary and associated documentation/tests. It does not modify the protected Legal Core, enable an adapter, perform an external request, determine Iranian law, make a currentness claim, or create Human/official-source/ChatGPT live acceptance.

The original independent review remains historical evidence for the pre-amendment candidate. Under the governing finite-release rule, this is the one permitted bounded P1 correction; no recursive independent-review cycle is created. Verification completed with the two targeted adversarial cases, the 111-test deterministic matrix (107 Pass, 0 Fail, 0 Error, 4 deliberately Pending external-acceptance tests), and a 14-check static/runtime validation pass.

## Operator rule

Do not install or use both the earlier RC1 package and this amendment in the same runtime directory. Use the amended delivery only after verifying its checksum and running its local verification instructions. All official-source adapters remain disabled until separate adapter-specific live qualification and Human governance acceptance.
