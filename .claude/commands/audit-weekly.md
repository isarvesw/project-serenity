---
name: audit-weekly
description: invokes auditor for thesis compliance check on that week's progress
---

Prepare for weekly audit:

1. First, run a git diff to see what changed this week
2. Generate a summary of new files and modifications
3. Then invoke @trading-auditor with this context:
   "Review the following changes from this week for thesis compliance: [insert changes summary]"