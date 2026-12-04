# GitOps remediation

`IsolatedGitPreview` prepares a real immutable Git commit and a local review ref from the exact
approved field restoration. It requires a bare repository inside an explicit isolated root,
with no remotes, an exact base revision and a matching `workload.json` identity. It preserves
the original target branch. The contract test creates a separate repository, records real Git
commits and verifies the prepared diff preserves unrelated files and values.

The PostgreSQL Saga currently stages a simulated merge after simulated review and deterministic
CI. Its controller step updates actual persisted simulated configuration. A Git preview ref is
a development artifact. Automated Git merge, remote GitHub pull requests and native GitOps
controller acceptance remain open. The application source repository is separate from workload
configuration.
