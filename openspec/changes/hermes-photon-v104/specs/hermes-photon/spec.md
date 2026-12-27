# Hermes + Photon migration

## ADDED Requirements

### Requirement: Complete layer accounting
The candidate SHALL account for every RHODIZ layer file in the live capture by porting it or adjudicating it by name with evidence.

#### Scenario: Missing piece
- **WHEN** a capture piece is neither ported nor adjudicated
- **THEN** the candidate is not complete for an independent automator

### Requirement: Photon versions
The Photon sidecar SHALL use spectrum-ts 12.18.0 and @photon-ai/advanced-imessage 2.5.0.

#### Scenario: Version check
- **WHEN** the sidecar manifest and lockfile are inspected
- **THEN** both exact versions are present

### Requirement: No public RHODIZ layer
The RHODIZ layer SHALL NOT be pushed to the public upstream fork, and no secret value SHALL enter the candidate.

#### Scenario: Preservation
- **WHEN** preservation is considered
- **THEN** it happens only to a verified private repository with Actions off and a clean secret scan
