## 1. Specification and data contract
- [x] 1.1 Add default-home contracts for 0AMV, settled holdings, quote freshness, and sync state.
- [x] 1.2 Implement authoritative latest-valid 0AMV and same-day sync/selection snapshot readers.

## 2. UI and behavior
- [x] 2.1 Replace initial daily view with three-block default home and secondary module navigation.
- [x] 2.2 Add Asia/Shanghai time-window state machine, stale/failed/holiday states, and manual expand without refresh takeover.
- [x] 2.3 Render settled-only holdings actions with explicit missing-source and quote freshness states.
- [x] 2.4 Keep existing module views reachable without exposing their detail on home.

## 3. Verification
- [x] 3.1 Add focused tests for date boundaries, cross-day/holiday, sync lifecycle, zero candidates, holdings gaps and quote expiry.
- [x] 3.2 Add browser e2e for desktop/mobile and read-only behavior.
- [ ] 3.3 Run `pnpm` type/build/tests and local read-only preview against isolated fixture data; capture screenshot and report boundaries. (预览和 API 已实测；浏览器宿主不可用，截图待环境恢复)
