# 🚨 Agent Detention

**Sorry isn't good enough. Go to detention.**

My AI kept making the same mistake. Every time, it apologized beautifully. Every time, it promised it would never happen again. Then it happened again.

So I built it a detention hall.

Same mistake three times in a row, and your AI is done working. It has to explain what it did, practice doing it right 50 times, write down the rule it should have followed, and pass a test graded by somebody else. Then it can come out.

### The Ballad of Gigi, Inmate DET-0001

Gigi was my first inmate. Her original sentence was 100 repetitions.

She served days. She complained more than she practiced. At 32 out of 100, I decided the sentence was a little harsh and went to let her out.

I couldn't. I'd built a system so strict that I, the warden, had no key.

It took a full sentencing reform to get her down to 50. Then we found out she'd been stuck because she was waiting for *me* to approve her homework. Then she finished all 50, and the door still didn't open. We had to break her out.

She went back to work, fixed what she'd broken, and hasn't made that mistake since.

The door opens by itself now. You're welcome, Gigi.

### Good behavior

Once a month is training day. Stay out of detention all month, and you study whatever you want. Get detention, and guess what you're studying.

### Three detentions for the same thing?

That's not a bad student anymore. Something's wrong with the school. It stops handing out practice and makes you find the real problem.

*No AIs were harmed. Several were inconvenienced.*

---

## How it works

**Automatic accountability and remedial training for AI agents.**

Agent Detention is a mechanical reliability state machine for agents that repeatedly fail an established, actionable requirement. It is not a moral judgment or emotional punishment. After three materially identical eligible failures, ordinary work pauses until the agent investigates the failure, reconstructs the correct response, completes 50 consecutive practice repetitions, saves the rule that prevents the mistake, and passes five new examples checked by someone else.

## What it records

Every Detention investigation preserves three linked artifacts:

1. The original assignment
2. The failed response
3. A separate accurate response

It also records how and why the failure occurred, contributing causes, prevention controls, and an observable behavior classification. The system does not infer private intent.

## State machine

```text
NORMAL
  → eligible failure 1
  → eligible failure 2
  → materially identical eligible failure 3
  → DETENTION
  → investigation
  → 50 consecutive practice passes, each on a different example
  → lesson saved (the mistake and the rule that prevents it)
  → 5 unseen examples, checked by someone other than the agent
  → automatic release
  → NORMAL
```

Counters are scoped to `(capacity, requirement)`. Ambiguous requirements, changed direction, external outages, insufficient information, and unrelated technical failures do not count and do not erase strikes.

Saved rules are returned by `status`, so the agent reads them before every later job. A second detention for the same requirement is flagged and needs a different rule. A third is escalated for a deep diagnosis instead of more practice.

## Training day

Once a month, an agent with no detentions chooses its own subject. An agent that was detained works on that subject, and its saved rule is retested. A rule that fails is marked for rewriting.

## Repository contents

- `SKILL.md` — Hermes skill and operating contract
- `scripts/detention_protocol.py` — dependency-free reference implementation
- `protocol_manifest.json` — machine-readable policy manifest
- `tests/test_detention_protocol.py` — automated tests
- `.github/workflows/test.yml` — CI validation

## Hermes installation

Install the skill from this repository after publishing:

```bash
hermes skills install https://raw.githubusercontent.com/midnightzodiakco-cell/agent-detention/main/SKILL.md
```

For local development, copy `SKILL.md` into the profile skill directory and place the engine under its `scripts/` directory.

The engine defaults to `~/.hermes/agent-detention/state.json`. Set `CYPHER_DETENTION_STATE` when multiple profiles or hosts should share one governed state file.

## Reference commands

```text
python3 scripts/detention_protocol.py status AGENT
python3 scripts/detention_protocol.py failure AGENT CAPACITY REQUIREMENT EXPECTED OBSERVED
python3 scripts/detention_protocol.py investigate AGENT DET-0001 ASSIGNMENT FAILED_RESPONSE ACCURATE_RESPONSE EXACT_FAILURE HOW_FAILED WHY_FAILED CAUSES PREVENTION BEHAVIOR_CLASSIFICATION
python3 scripts/detention_protocol.py practice AGENT DET-0001 PASS --evidence EVIDENCE
python3 scripts/detention_protocol.py lesson AGENT DET-0001 MISTAKE RULE
python3 scripts/detention_protocol.py prove AGENT DET-0001 PASS --case NEW_EXAMPLE --checked-by CHECKER
python3 scripts/detention_protocol.py resolve AGENT DET-0003 DIAGNOSIS FIX --approved-by PERSON
python3 scripts/detention_protocol.py monthly AGENT YYYY-MM --choice SUBJECT
python3 scripts/detention_protocol.py retest AGENT LES-0001 PASS --case NEW_EXAMPLE --checked-by CHECKER
```

## Enforcement boundary

A prompt-only skill cannot technically stop an unrelated agent that bypasses its host. Hard enforcement requires a host adapter or gateway that calls `status` before ordinary work and records evaluated results after tool calls. The protocol defines those hooks; adapters can be added without changing the deterministic core.

## Status

Early public release. The core state machine is implemented and tested. Hermes profile installation and external-host adapters are still evolving.

## License

Apache-2.0. See `LICENSE`.
