# The Fourth Judge contributor workflow

- Give each independent change its own short-lived branch. Start from the latest target branch. If a checkout contains unrelated work, use a separate worktree and preserve those files.
- Keep the scope small. Test each working increment and commit it promptly with a clear message describing the change. Use the configured Git identity, with no added coauthors.
- Stage the intended paths explicitly. Review the staged diff and the complete outgoing commits before pushing. Never commit or publish passwords, API keys, tokens, private keys, credentials, personal data, databases, backups or private release bundles. Keep local settings, runtime state and generated output out of Git. If sensitive material is present, stop before publishing and report the issue without repeating its contents.
- Push the working branch and open a small pull request. Explain what changed, why it matters and how it was tested in plain English. Keep follow-up commits for the same change on that PR. Link the PR and disclose any missing checks.
- For bug fixes, reproduce the problem and add a regression test where practical. Read review comments and CI results. Keep fixes focused and avoid unrelated formatting changes.

## Before merging

1. Brief the owner in the active Codex conversation before each merge. Include the PR link, target, what changes, why, checks and results, risks and how to undo it. A briefing is required even when no reply is needed. If the owner cannot receive the briefing, leave the PR open.
2. You may merge a small, routine, reversible PR from this project after that briefing without waiting for a reply. Examples include copy, layout, tests and isolated bug fixes. Review the entire diff, including dependencies. Changes to significant model behavior or scoring, security, permissions, privacy, migrations, data retention, public deployments or merge policy require explicit owner approval. Ask if scope or impact is unclear. Never take destructive or irreversible steps without approval.
3. Check the current target and PR head, outstanding reviews and required checks. Test the combined change locally, including the affected regression tests and a build for UI changes. Report unavailable coverage. Hold drafts, unresolved objections, failing or pending checks, conflicts and unreviewed changes. If the target or head changes, review and test again and update the briefing before merging.
4. Use GitHub's PR merge flow with the reviewed head commit. Respect branch rules. Never push directly to the default branch, force-push, or auto-merge an untrusted contribution. Verify the resulting commit and report the PR link, merge result and anything left open. Merging does not authorize deployment.
