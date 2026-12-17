## ADDED Requirements
### Requirement: Run a deterministic daily pipeline
The local scheduler MUST invoke one fixed command and let scripts control stage transitions.

#### Scenario: Restart after interruption
- **WHEN** a run is interrupted after market data verification
- **THEN** a restart revalidates dated evidence and resumes unfinished work without duplicating valid stages or running concurrent writers

#### Scenario: Required data missing
- **WHEN** any tradable stock lacks verified data after bounded retries
- **THEN** selection is blocked and the run reports incomplete coverage

#### Scenario: Active market value late
- **WHEN** only target-day 0AMV is unavailable
- **THEN** run all enabled strategies on isolated verified inputs excluding 0AMV and report degraded status and actual gate behavior

### Requirement: Deliver auditable results
The runner MUST verify research coverage and persist ordered delivery receipts per date and part.

#### Scenario: Uncertain delivery
- **WHEN** delivery times out or a sending process dies before recording a receipt
- **THEN** stop further delivery pending reconciliation and never automatically resend confirmed or uncertain parts

#### Scenario: Distinct outcomes
- **WHEN** the day is closed, selection is empty, research is incomplete or a full result is ready
- **THEN** produce distinct dated reports and matching list and reason messages without reusing prior results
