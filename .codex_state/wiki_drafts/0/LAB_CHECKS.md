# Batch 0 (the B pages): HQ 2026-12-26 item 1
- **Node Configuration:** desktops are sent to [[Desktop Configuration with Puppet]] first, because `node_base_desktop`
  needs `log_target` (no default) and the first agent run fails without it; the values block's BASE comment says the
  same. Text only, no block or example changed, so nothing to run. The Desktop page (batch 4) already sends the reader
  back here for steps 1 to 5, and batch 4's lab check followed that order on desk1 (wiki_drafts/4/LAB_CHECKS.md).
- Puppet Master Configuration and Rsyslog Centralized Logging: unchanged since the wiki's ffde06d; the Master page keeps
  its release example until the first release branch exists (HQ 2026-12-26 item 15).
