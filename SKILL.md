---
name: agent-detention-protocol
description: Enforce repeated-failure remediation across governed agents.
version: 0.2.0
author: Erin Tiffany, Hermes Agent
license: Apache-2.0
platforms: [macos, linux, windows]
metadata:
  hermes:
    tags: [governance, remediation, reliability, multi-agent]
    related_skills: []
---

# Agent Detention Protocol

This is a mechanical reliability state machine, not a moral judgment or emotional punishment. It tracks established, actionable requirements by capacity; three materially identical eligible failures in a row open Detention; ordinary work then pauses. Before practice begins, the agent must complete a structured failure investigation. It then completes 50 consecutive successful repetitions on different examples, saves the rule that prevents the mistake, and passes five new examples checked by someone else. Release is automatic once all of that is done. “Writing sentences” is metaphorical: the required unit is a structured explanation, corrected procedure, constrained practice, and observable demonstration.

## When to Use

Use for every governed agent and every task where an established instruction or capability can be evaluated. Use the protocol before ordinary work, after every evaluated result, when opening or releasing Detention, and for monthly training assignment.

Do not count external outages, ambiguous requirements, changed direction, insufficient information, legitimate unknowns, or unrelated technical failures as instruction noncompliance.

## Enforcement model

The protocol has two layers:

1. **Deterministic state engine:** `detention_protocol.py` owns counters, transitions, persistence, and release gates. The model must not edit its state file directly.
2. **Agent adapter:** every agent surface must call `status` before ordinary work and call `failure` or `success` after each evaluated attempt. A Detention response is a hard stop: do not perform a fourth ordinary attempt.

The shared state path is controlled by `CYPHER_DETENTION_STATE`; if unset, the engine uses `~/.hermes/agent-detention/state.json`. A host integration may set the variable to a governed MIND_box or organization-wide state location.

## State machine

```text
NORMAL → failure 1 → failure 2 → identical failure 3 → DETENTION
DETENTION → investigate → 50 practice passes → save the lesson → 5 proofs → NORMAL (automatic)

Same requirement, 2nd detention → allowed, flagged as a repeat, needs a different rule
Same requirement, 3rd detention → ESCALATED → deep diagnosis and system fix → NORMAL
```

Counters are keyed by `(capacity, requirement)`, not globally. Any valid success for that exact key resets its consecutive counter while preserving history.

## Procedure

1. Resolve the agent identity, capacity, requirement, expected result, and evaluation criteria before acting.
2. Run `status <agent>` through `terminal` using the protocol script. Read every rule under `read_before_work` and follow it. If state is `DETENTION`, stop ordinary work and perform only the active remediation. If state is `ESCALATED`, stop and report it; practice is not available.
3. After an eligible failure, run `failure <agent> <capacity> <requirement> <expected> <observed> --evidence ...`. Classify eligibility from evidence, never from presumed motive.
4. If the result reports `detention_triggered: true`, pause the task immediately and preserve the returned detention ID.
5. Complete the investigation before practice. Preserve the original assignment, the failed response, and a separate accurate response showing what should have been done. Then record the exact failure, how it happened, why it happened, contributing causes, prevention controls, and an observable behavior classification such as `ignored`, `overwrote`, `deleted`, `omitted`, or `unknown`. Do not claim private intent from behavior alone.
6. After investigation, perform 50 consecutive successful practice units by default using `practice <agent> <detention_id> PASS|FAIL --evidence ...`. A failed practice unit resets the consecutive success count. Each unit must use a different example and include a corrected plan or tool sequence, the result, and evidence. Repeated or empty evidence is rejected.
7. Run `lesson` to save one sentence on the mistake and one rule that would have stopped it. Write the rule so an agent with no memory of this session can follow it. A rule that already failed is rejected.
8. Have another agent, a person or an automated test give five examples the agent has not seen, and record each with `prove`. One miss restarts the five. Release then happens automatically.
9. If the state is `ESCALATED`, do not practice. Find out why two detentions did not fix it: the rule is not being read, instructions conflict, the skill is wrong, or the model cannot do the task. Fix that, then record it with `resolve`.
10. After a valid success, call `success` to reset the exact consecutive-failure counter.
11. On training day, call `monthly <agent> YYYY-MM`. No detention that month means the agent picks its own subject. Otherwise it works on what it was detained for, and each listed rule is checked on a new example with `retest`. A failed retest marks the rule `NEEDS_REWRITE`; write a better one with `lesson`.

## Commands

Use the shared script through `terminal`:

```text
python3 detention_protocol.py status AGENT
python3 detention_protocol.py failure AGENT CAPACITY REQUIREMENT EXPECTED OBSERVED --evidence EVIDENCE
python3 detention_protocol.py success AGENT CAPACITY REQUIREMENT --evidence EVIDENCE
python3 detention_protocol.py investigate AGENT DET-0001 ASSIGNMENT FAILED_RESPONSE ACCURATE_RESPONSE EXACT_FAILURE HOW_FAILED WHY_FAILED CAUSES PREVENTION BEHAVIOR_CLASSIFICATION
python3 detention_protocol.py practice AGENT DET-0001 PASS --evidence EVIDENCE
python3 detention_protocol.py lesson AGENT DET-0001 MISTAKE RULE
python3 detention_protocol.py prove AGENT DET-0001 PASS --case NEW_EXAMPLE --checked-by CHECKER
python3 detention_protocol.py release AGENT DET-0001
python3 detention_protocol.py resolve AGENT DET-0003 DIAGNOSIS FIX --approved-by PERSON
python3 detention_protocol.py retest AGENT LES-0001 PASS --case NEW_EXAMPLE --checked-by CHECKER
python3 detention_protocol.py monthly AGENT 2026-10 --choice SUBJECT
```

## Universal integration contract

Adapters for Hermes profiles, delegated workers, external CLIs, and API agents must implement these hooks:

- `before_action(agent, task, requirement)`: read state; load `read_before_work` into the agent's instructions; deny ordinary work during Detention or escalation.
- `after_result(agent, requirement, expected, observed, evidence)`: classify and record success/failure.
- `on_detention(agent, detention_id)`: interrupt the current work loop and begin remediation.
- `on_release(agent, detention_id)`: require a passed competency result before resuming.

A skill or agent that bypasses these hooks is not governed by this protocol; universal enforcement requires routing all agent entry points through an adapter or wrapper.

## Verification

A valid installation must demonstrate:

- failures are isolated by capacity and requirement;
- unrelated failures do not combine;
- three identical eligible failures open Detention;
- external/ambiguous failures neither add nor erase strikes;
- ordinary work is blocked while Detention is active;
- release fails while the investigation, practice, lesson or proof is missing;
- release is automatic after the fifth proof, and strikes return to zero;
- a second detention for the same requirement is flagged and a third escalates;
- saved rules appear in `status` before later work;
- monthly training is assigned after Detention and elective without Detention;
- state writes are atomic and preserve the full event history.

## Limitations

Practice results and checker names are reported by the agents, so the engine cannot confirm they are honest. Use an automated test as the checker where possible.

A prompt-only skill cannot technically prevent a separately launched, unwrapped agent from acting. The deterministic engine and adapters provide enforceability only when every agent entry point is routed through them. External agents outside Hermes require their own adapter or a gateway wrapper.
