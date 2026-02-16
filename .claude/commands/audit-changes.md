---
name: audit-changes
---

Let me prepare an audit of recent changes:

1. Run: git log --since="1 week ago" --name-only
2. Identify which files changed
3. Read those files
4. Now invoke @trading-auditor with:
   "Audit these specific changes: [list files and changes]"