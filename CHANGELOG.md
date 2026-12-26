# Changelog

## 0.2.0

- Saves a lesson from every detention and returns it in `status` before later work.
- Requires five unseen examples, checked by someone other than the agent.
- Rejects empty or repeated practice evidence.
- Releases automatically when every step is done.
- Flags a second detention for the same requirement and escalates a third.
- Retests saved rules on training day.
- Fixed: an outage or unclear request no longer erases strikes.
- Fixed: strikes return to zero on release, so one later slip no longer reopens detention.
- Corrected the skill's license field to Apache-2.0 and removed compiled files.

## 0.1.0

- Initial public packaging of the Agent Detention protocol.
- Added deterministic three-failure state machine.
- Added assignment, failed-response, and accurate-response investigation records.
- Updated the default and active-policy practice quota from 100 to 50; completed repetitions are preserved during migration.
- Added competency-gated release and monthly training policy.
