# SilentGuard — Problem, Neglectedness, and Prior Art Research

## 1. Connection to "After the Headlines"
Major disasters—such as the 6 February 2023 earthquakes in Türkiye—briefly spotlight how emergency infrastructure fails disabled people: voice-only emergency hotlines, emergency broadcasts without Turkish Sign Language (TID) or captions, and audible-only camp announcements. After media headlines fade, everyday building emergencies (fire and smoke alarms in homes, dormitories, and schools) continue to rely on the same exclusionary default: **a loud, unacknowledged acoustic siren**.

## 2. Why Conventional Alerts Fail Deaf, Hard-of-Hearing, and Autistic People
- **Deaf & Hard-of-Hearing (DHoH)**: May miss audible-only alarms entirely, especially when asleep or away from visual strobes.
- **Autistic & Sensory-Sensitive Individuals**: Standard alarms (often 85–110 dBA) can trigger sensory overload, physical pain, disorientation, or freeze/shutdown responses—making it hard to act or communicate during the critical window. (Experiences vary widely by individual.)
- **The Unclosed Loop**: Even when a phone vibrates or flashes, conventional systems **do not verify** whether the person received, understood, or acted on the alert—nor do they notify a trusted supporter when the person fails to respond.

## 3. Existing Solutions & The Neglected Gap
| Capability | Standard Building Alarm | Apple Sound Recognition / Android Sound Notifications | Caregiver Panic Buttons | **SilentGuard (Prototype)** |
| --- | --- | --- | --- | --- |
| Acoustic alarm detection | N/A (is the source) | Yes (on-device ML) | No | Yes (YAMNet + custom head) |
| Accessible non-flashing alert | Strobe only (some buildings) | Push / vibration / flash | N/A | Large text, high contrast, non-flashing visual, optional vibration/audio |
| Explicit Ack / Help Request | No | No | Manual only | Yes (idempotent state transitions) |
| Timeout escalation to supporter | No | No | No | Yes (configurable server-side timer) |
| Supporter receipt confirmation | No | No | Partial | Yes (independent session + timestamped receipt) |
| Explicit safety self-report | No | No | No | Yes (silence/normal biometrics never auto-resolve) |
| Consent & privacy controls | N/A | On-device audio | Varies | Consent-gated GPS, no default raw audio storage |

**Neglected Gap**: Existing accessibility tools stop at *one-way detection*. No mainstream consumer tool closes the **two-party emergency communication loop** between an acoustic alarm, an accessible low-overload user prompt, timeout-based caregiver escalation, confirmed caregiver receipt, and explicit user safety confirmation.

## 4. Strict Honesty & Safety Boundaries
- SilentGuard is a **research/hackathon prototype**, NOT a certified life-safety or medical device.
- Acoustic classification is probabilistic; absence of detection is **not** proof of safety.
- WESAD laboratory stress signals are optional physiological context, **not** a diagnosis of autism, panic, or freezing, and **never** suppress an acoustic alert.
- SilentGuard does **not** detect or predict earthquakes, nor does it place automated emergency-service (112/911) calls.
