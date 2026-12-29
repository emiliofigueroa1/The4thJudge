# The Fourth Judge contributor workflow

- Give each independent change its own short-lived branch. Start from the latest target branch. If a checkout contains unrelated work, use a separate worktree and preserve those files.
- Keep the scope small. Test each working increment and commit it promptly with a clear message describing the change. Use the configured Git identity, with no added coauthors.
- Stage the intended paths explicitly. Review the staged diff and the complete outgoing commits before pushing. Never commit or publish passwords, API keys, tokens, private keys, credentials, personal data, databases, backups or private release bundles. Keep local settings, runtime state and generated output out of Git. If sensitive material is present, stop before publishing and report the issue without repeating its contents.
- Push the working branch and open a small pull request. Explain what changed, why it matters and how it was tested in plain English. Keep follow-up commits for the same change on that PR. Link the PR and disclose any missing checks.
- Routine branch pushes and PRs are authorized. Leave merging to the owner. Ask before any irreversible or destructive action, including rewriting shared history, discarding work, deleting data or deploying to a live site. Never push directly to the default branch.
- For bug fixes, reproduce the problem and add a regression test where practical. Read review comments and CI results. Keep fixes focused and avoid unrelated formatting changes.
