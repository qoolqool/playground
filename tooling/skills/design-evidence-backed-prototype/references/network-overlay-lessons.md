# Network overlay lessons

These are the concrete lessons from a multi-track connectivity prototype. Use them as a checklist for a new prototype with similar requirements: several candidate technologies, a production constraint, a testbed that must produce defensible numbers, and a decision that has to survive review.

## What the prototype was really deciding

The decision was not "which protocol is fastest". It was "which connectivity architecture can carry a multi-party transaction flow when no participant controls another's firewall". That reframing made the comparison fair:

- Every track was forced through the same lifecycle: relay first, exchange endpoint metadata, attempt a direct path, validate identity, upgrade if it worked, monitor, fall back if it degraded.
- The relay became the baseline, not the fallback.
- Direct connectivity became an optimisation, not a requirement.
- The transport became a replaceable component inside an architecture of registry, relay, path policy, and audit.

A new prototype should write that reframing down before it chooses a technology.

## What to settle before the first campaign

### Before the first campaign

1. **Write the measurement layer and triggers before the timer.**
   Path change, first relay reply, first transaction, and end-to-end completion are different events. A credential-to-connectivity requirement cannot be measured from the client command. An end-to-end SLA cannot be measured with tunnel latency. The later correction of these frames was more expensive than writing them first.

2. **Force all candidates through one lifecycle.**
   Comparing a direct-first protocol with a relay-first protocol on latency answers different questions. The lifecycle must be identical before the numbers are comparable.

3. **Build the baseline and clean-state checks first.**
   Stale connection tracking changed direct-path success from 100 percent to 47 percent. A baseline that is not defined rule for rule is not a baseline.

4. **Prove the fault reached the condition.**
   A port block that the client routes around, a block on a segment the relay does not use, a proxy that leaves UDP open, and a route comparison without the destination service all produced numbers about the wrong condition. The injector running is not proof.

5. **Keep the raw record and the harness revision.**
   Terminal corruption, unit ambiguity, and a missing destination service all became defects because the raw evidence was thin. Capture the raw log, the configuration, the harness revision, and the path label from the system.

6. **Run campaign zero as a harness test.**
   The first campaign should find the missing readiness checks, the unreachable faults, the timer mistakes, and the generator limit. Label it harness evidence, then freeze the harness and start campaign one.

7. **Record baseline failures in the same window.**
   A full outage that added no failures beyond the baseline did not show an outage effect. Subtract the baseline before attributing a failure to the fault.

### Before claiming availability or scale

8. **Independent failure domains from day one.**
   Two relay processes on one host measure software isolation, not high availability. A second relay is necessary and not sufficient.

9. **Test the reset path, not only the automatic path.**
   A direct upgrade that fires once per relay connection, or a fallback that needs a peer restart, is a lifecycle property. Test the forced reset and the re-upgrade.

10. **Proxy configured is not proxy-only.**
    A proxy that carries TCP while UDP remains open leaves the direct path alive. To test a proxy-only participant, block UDP and prove the data path used the proxy.

11. **Expiry is not deletion.**
    An expired credential may leave the data plane running. Test expiry and deletion separately, and say which one enforces revocation.

12. **Control-plane restart and revocation belong in the first matrix.**
    They decide whether the architecture is admissible. They are not integration polish.

13. **Plan the scale path early.**
    Three peers can choose an architecture and eliminate options. They cannot size one. Plan the 10, 25, and 50 participant runs, the multi-host runs, and the relay load before the first production claim.

14. **Measure the generator.**
    A 5.5 transaction-per-second result bounded by the test harness is not relay capacity. Measure the generator's headroom or say the capacity is unknown.

15. **Loss and reorder, not only delay.**
    A TCP relay under loss becomes head-of-line blocking. A delay-only profile never exercises the failure mode that decides the latency bound.

### Before publication

16. **Write the evidence register from the first run.**
    A register written after the report is a reconstruction. Keep the run ID, question, condition, fault and layer, metric and layer, triggers, verdict, grade, caveat, and raw path as the run happens.

17. **Keep invalid runs.**
    The invalid run explains why a later run disagrees. Grade it and cite the defect. Deleting it hides the instrument error.

18. **Record contradictions rather than averaging them.**
    Two campaigns can both be real under different restart methods, connection states, or cache conditions. Quote both and say which one the decision leans on.

19. **Do not compare path and payment layers.**
    A path change is not a transaction recovery. A tunnel latency is not an end-to-end SLA. This was the most repeated correction in the overlay work.

20. **Do not let a summary label outrun the raw log.**
    A cell labelled relay was direct on an alternate port. A proxy run labelled relay was direct. A result summary is not evidence until it agrees with the record.

21. **Check counts, grades, and defects mechanically.**
    Stale "seven defects" and "eleven defects" survived in secondary pages after the register changed. Run the trace and docs checks before release.

22. **State what the prototype does not prove.**
    The scope page is not a disclaimer. It is the boundary of the decision: three peers, one host, open-source inspection, no loss, no commercial firewall, no production identity delivery.

## Coverage wishlist

Ordered by how soon the answer is needed, not by how interesting it is.

### Before a production pilot

| Gap | Why it matters | Evidence that would close it |
| --- | --- | --- |
| 10, 25, and 50 participants | Three peers cannot size the relay, registry, or onboarding load | Onboarding time per participant, relay throughput, registry latency, direct-path rate as count grows |
| Two relays on separate hosts and paths | One host measures software isolation, not failure-domain isolation | Failover and transaction recovery with one host or path removed |
| Transaction-level relay recovery | Path change is not transaction recovery | Time to a completed transaction under a relay stop, on production-shaped hosts |
| Packet loss and reorder on the relay leg | TCP head-of-line blocking is the missing failure mode | Latency and success under loss and reorder, not only delay |
| Commercial firewall and proxy | Open-source classification is not the participant's appliance | Pilot with one participant's actual firewall and proxy policy |
| Proxy-only participant | A configured proxy with UDP open does not test proxy-only | UDP blocked, control and data path proven through the proxy |
| Credential delivery at scale | A file-generated credential is not a production onboarding flow | Out-of-band delivery, short expiry, single use, audit trail |

### During a pilot

| Gap | Why it matters | Evidence that would close it |
| --- | --- | --- |
| Long soak, 24 to 72 hours | Rekey, reconnect, and memory growth are not exercised by a scenario | Transaction success, memory, rekey, and reconnect counts over time |
| Re-upgrade after a network change | A one-shot upgrade leaves a peer relayed until restart | Forced path change and re-upgrade rate |
| Browser instrumentation reliability | A baseline failure voids the path assertion | Corrected instrumentation run that can assert path independently |
| Real peer-to-peer relay capacity | A harness-bound 5.5 TPS is not relay capacity | Load generator with headroom, relay the measured bottleneck |
| Revocation under load | Revocation was tested on an idle set | Time to revoke while transactions are in flight |
| Audit output | Path and transaction records are a design, not a measured feed | A transaction record with path, time, and reason for change |

### Before a transport change

| Gap | Why it matters | Evidence that would close it |
| --- | --- | --- |
| Control plane parity | A new transport without registry, policy, and audit is not a replacement | Feature parity and a run under the same injections |
| Inbound proxy standardisation | The relay leg can proxy outbound UDP; the direct upgrade needs inbound capability | A standard or a stable implementation, with a test |
| Stable release and security assessment | A pre-1.0 library is not a production dependency | Stable API, third-party review, audit output |
| Post-quantum path | The kernel transport has no post-quantum mechanism | Assessment and a tested migration path |

### Architectural questions

| Gap | Why it matters | Evidence that would close it |
| --- | --- | --- |
| Mesh with an audit record | Removing the switch removes the intermediary's record | A compliance design and a measured alternative record |
| Multi-anchor routing | A second anchor is a scale and latency decision | Routing policy, failure behaviour, relay load distribution |
| IPv6 direct | Global reachability removes the traversal problem | Participant reachability survey and firewall behaviour |
| Browser identity model | A name and shared secret is not a revocable identity | Per-participant credential from the same registry |
| Relay operator and data residency | The relay sees metadata even when payload is encrypted | Operator model and a residency assessment |

## Defects that are likely to recur

| Defect | What it looks like | Guard |
| --- | --- | --- |
| Label drift | A cell labelled relay used a direct path | Read the path from the system, not the fault |
| Baseline gap | A path assertion came from a run whose baseline failed | Gate the run on a successful baseline transaction |
| Cross-layer timing | Path change compared with transaction recovery | Write the layer and trigger before the timer |
| Unreached fault | A block outside the path, a proxy with UDP open | Prove reachability from counters, path, or capture |
| Missing dependency | A route comparison without the destination service | Health-check every service the claim depends on |
| Harness bottleneck | Capacity limited by the load generator | Measure generator headroom |
| Unit ambiguity | A corrupted value that could be hours or seconds | Treat as a timeout, not a measurement |
| Baseline subtraction | Outage failures counted without baseline failures | Compare the same window and subtract |
| One-host HA | Two relay processes on one host called redundant | Separate hosts and paths before an availability claim |
| Stale counts | "Seven defects" after the register held twelve | Trace counts from the register |

## What to keep

- The decision record with chosen and rejected options.
- The evidence register with invalid runs and contradictions.
- The failure register with mechanism, evidence, consequence.
- The scope and simulations table with a revisit trigger per simplification.
- The coverage wishlist with an owner and a trigger.
- The raw captures, harness revision, and configuration for every load-bearing run.
- The negative results. They explain why the architecture is shaped the way it is.
