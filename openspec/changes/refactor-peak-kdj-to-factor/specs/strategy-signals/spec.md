## ADDED Requirements
### Requirement: Peak-KDJ Defaults To Auxiliary Factor Use
The system SHALL keep `peak_kdj` registered for research and overlays while excluding it from the default daily enabled strategy set.

#### Scenario: Daily selection loads enabled strategies
- **WHEN** the system loads configured daily selection strategies
- **THEN** `peak_kdj` is not included by default
- **AND** `peak_kdj` can still be instantiated explicitly by name

### Requirement: Expose Fill-Pit Retest As Structured Factor
The system SHALL expose the peak/KDJ fill-pit pattern as a reusable structured factor instead of requiring consumers to depend on the standalone strategy.

#### Scenario: A strategy or decision flow inspects fill-pit context
- **WHEN** a K-line history is evaluated for the fill-pit pattern
- **THEN** the factor returns a structured snapshot with pass status, target peak, latest peak, pit depth, price distance, KDJ values, and score inputs
- **AND** consumers can use the factor for ranking or explanation without making it a hard entry filter

### Requirement: B1 Strategies Treat Fill-Pit As Ranking Bonus
The B1 strategy family SHALL treat fill-pit retest as a small ranking and explanation bonus rather than a required entry condition.

#### Scenario: A B1 candidate also matches fill-pit retest
- **WHEN** a B1 candidate matches the fill-pit factor
- **THEN** the candidate remains selected because of the B1 rules
- **AND** the fill-pit factor contributes a bounded positive score bonus and factor hit metadata
