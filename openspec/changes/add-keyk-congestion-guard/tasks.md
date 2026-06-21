## 1. Implementation
- [ ] 1.1 Add an optional `max_daily_signal_count` parameter to `zhixing_b2_key_k`, defaulting to disabled.
- [ ] 1.2 Apply the filter after raw key_k/B2 key_k signal precompute by counting original same-day hits.
- [ ] 1.3 Preserve default behavior when the parameter is omitted or null.
- [ ] 1.4 Include the congestion-filter setting in strategy rationale/profile metadata where candidates are explained.

## 2. Validation
- [ ] 2.1 Unit test that default precompute behavior is unchanged.
- [ ] 2.2 Unit test that a crowded day above the threshold is removed from `zhixing_b2_key_k` signals.
- [ ] 2.3 Rerun the 2020-2026 selected matrix with the production strategy parameter and compare payoff/profit-factor against the research wrapper.
- [ ] 2.4 Document the payoff-first evidence and the selected research default.
