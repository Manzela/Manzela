<p>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="profile/hero-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="profile/hero-light.svg">
    <img src="profile/hero-light.svg" width="840" alt="Daniel Manzela — I build AI products that take real work off people's plates—and the guardrails that make them safe to run without someone babysitting every step.">
  </picture>
</p>

Most AI demos look great for five minutes and fall apart on real jobs. They forget what you decided yesterday, burn through budgets, or quietly mark broken work "done." My projects focus on the practical plumbing around the model: shared memory across tools, hard spending limits, and separate checks before anything ships.

<p>
  <a href="https://always-on.cloud"><picture><source media="(prefers-color-scheme: dark)" srcset="profile/pills/alwayson-dark.svg"><source media="(prefers-color-scheme: light)" srcset="profile/pills/alwayson-light.svg"><img src="profile/pills/alwayson-light.svg" width="140" height="34" alt="always-on.cloud"></picture></a>
  <a href="https://manzela.github.io/Manzela/"><picture><source media="(prefers-color-scheme: dark)" srcset="profile/pills/portfolio-dark.svg"><source media="(prefers-color-scheme: light)" srcset="profile/pills/portfolio-light.svg"><img src="profile/pills/portfolio-light.svg" width="98" height="34" alt="Portfolio"></picture></a>
  <a href="https://medium.com/@manzela"><picture><source media="(prefers-color-scheme: dark)" srcset="profile/pills/writing-dark.svg"><source media="(prefers-color-scheme: light)" srcset="profile/pills/writing-light.svg"><img src="profile/pills/writing-light.svg" width="90" height="34" alt="Writing"></picture></a>
  <a href="https://linkedin.com/in/manzela"><picture><source media="(prefers-color-scheme: dark)" srcset="profile/pills/linkedin-dark.svg"><source media="(prefers-color-scheme: light)" srcset="profile/pills/linkedin-light.svg"><img src="profile/pills/linkedin-light.svg" width="98" height="34" alt="LinkedIn"></picture></a>
  <a href="mailto:danielq1603@gmail.com"><picture><source media="(prefers-color-scheme: dark)" srcset="profile/pills/email-dark.svg"><source media="(prefers-color-scheme: light)" srcset="profile/pills/email-light.svg"><img src="profile/pills/email-light.svg" width="178" height="34" alt="danielq1603@gmail.com"></picture></a>
</p>

<p>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="profile/masthead-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="profile/masthead-light.svg">
    <img src="profile/masthead-light.svg" width="840" alt="How these systems work: 01 Filter (check inputs first), 02 Run (focused AI step), 03 Verify (separate check), 04 Remember (shared memory across tools).">
  </picture>
</p>

## Projects

<table>
<tr>
<td width="50%" valign="top">

<a href="https://github.com/Manzela/alwayson-memory-mcp"><picture><source media="(prefers-color-scheme: dark)" srcset="profile/cards/alwayson-dark.svg"><source media="(prefers-color-scheme: light)" srcset="profile/cards/alwayson-light.svg"><img src="profile/cards/alwayson-light.svg" width="400" alt="AlwaysOn Memory — live"></picture></a>

Switch between Claude Code, Cursor, and ChatGPT without re-explaining your project every time. It gives 19+ AI tools one shared memory and handoff workspace, plus a small CLI to fix broken connections.

<code>npx alwayson-memory-mcp demo</code><br>
<sub><a href="https://always-on.cloud">always-on.cloud</a> · <a href="https://always-on.cloud/docs">Docs</a> · <a href="https://github.com/Manzela/alwayson-memory-mcp">GitHub</a></sub>

</td>
<td width="50%" valign="top">

<a href="https://github.com/Manzela/Antigravity-OS"><picture><source media="(prefers-color-scheme: dark)" srcset="profile/cards/agos-dark.svg"><source media="(prefers-color-scheme: light)" srcset="profile/cards/agos-light.svg"><img src="profile/cards/agos-light.svg" width="400" alt="Antigravity OS — live"></picture></a>

A safety layer for AI agents that enforces budget limits, records every step, and stops infinite loops before they get expensive. It runs in plain Python with no cloud setup required.

<code>pip install ag-os</code><br>
<sub><a href="https://pypi.org/project/ag-os/">PyPI</a> · <a href="https://manzela.github.io/Antigravity-OS/">Architecture</a> · <a href="https://github.com/Manzela/Antigravity-OS">GitHub</a></sub>

</td>
</tr>
<tr>
<td width="50%" valign="top">

<a href="https://github.com/Manzela/workforce-observability"><picture><source media="(prefers-color-scheme: dark)" srcset="profile/cards/workforce-dark.svg"><source media="(prefers-color-scheme: light)" srcset="profile/cards/workforce-light.svg"><img src="profile/cards/workforce-light.svg" width="400" alt="Workforce Observability — live"></picture></a>

A live dashboard for multi-step AI research teams. It shows what's finished, what's waiting for approval, and where an agent got stuck—built while automating commercial real-estate research.

<sub><a href="https://workforce-observability.grok.me/">Live dashboard</a> · <a href="https://manzela.github.io/Manzela/acquisition-agent.html">Case study</a> · <a href="https://github.com/Manzela/workforce-observability">GitHub</a></sub>

</td>
<td width="50%" valign="top">

<a href="https://github.com/Manzela/Agentic-Driven-SDLC"><picture><source media="(prefers-color-scheme: dark)" srcset="profile/cards/sdlc-dark.svg"><source media="(prefers-color-scheme: light)" srcset="profile/cards/sdlc-light.svg"><img src="profile/cards/sdlc-light.svg" width="400" alt="Agentic-Driven SDLC"></picture></a>

A workflow for AI coding agents where the agent writing code isn't allowed to mark its own task finished. A separate verifier has to run the tests and attach proof before anything counts as done.

<sub><a href="https://github.com/Manzela/Agentic-Driven-SDLC">GitHub</a></sub>

</td>
</tr>
<tr>
<td width="50%" valign="top">

<a href="https://github.com/Manzela/agent-dag-pipeline"><picture><source media="(prefers-color-scheme: dark)" srcset="profile/cards/agdag-dark.svg"><source media="(prefers-color-scheme: light)" srcset="profile/cards/agdag-light.svg"><img src="profile/cards/agdag-light.svg" width="400" alt="Agent DAG Pipeline"></picture></a>

The open-source content engine from TNG Shopper (my previous retail company, 2020–2026). It generated and checked 10.5M store product pages automatically, dropping anything that missed quality standards.

<sub><a href="https://manzela.github.io/pipeline-observatory/">Live observatory</a> · <a href="https://manzela.github.io/pipeline-observatory/case-studies.html">Search Console results</a> · <a href="https://github.com/Manzela/agent-dag-pipeline">GitHub</a></sub>

</td>
<td width="50%" valign="top">

<a href="https://atelier.autonomous-agent.dev"><picture><source media="(prefers-color-scheme: dark)" srcset="profile/cards/atelier-dark.svg"><source media="(prefers-color-scheme: light)" srcset="profile/cards/atelier-light.svg"><img src="profile/cards/atelier-light.svg" width="400" alt="Atelier — live"></picture></a>

An experimental UI design agent built for the Google for Startups AI Agents Challenge 2026. It checks every generated screen for accessibility and layout rules before showing you a result.

<sub><a href="https://atelier.autonomous-agent.dev">Live demo</a></sub>

</td>
</tr>
</table>

<sub>A nightly job checks each live dot above. If a site goes down, its dot turns hollow rather than showing a dead link as live.</sub>

**More code** — [**gemma4-vllm-deployment**](https://github.com/Manzela/gemma4-vllm-deployment) (a step-by-step guide and working config for running Google's Gemma 4 on a single GPU, including the 19 errors we hit along the way) · [**AutonomousAgent**](https://github.com/Manzela/AutonomousAgent) (a Docker setup for running a 24/7 personal agent with spending limits and sandboxes) · [**WP-Multisite**](https://github.com/Manzela/WP-Multisite) (a WordPress multisite template built for AI search crawlers) · [**WWAW**](https://github.com/Manzela/WWAW) (open-web agent experiments).

## Activity & writing

<p>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="profile/telemetry-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="profile/telemetry-light.svg">
    <img src="profile/telemetry-light.svg" width="840" alt="GitHub activity: commits across public repositories in the last 12 months and languages by bytes of code.">
  </picture>
</p>

<table><tr><td valign="top" width="50%">

**Recent releases**
<!--START_SECTION:releases-->
- [alwayson-memory-mcp — v3.2.0 — Companion CLI (setup, doctor, verify, demo)](https://github.com/Manzela/alwayson-memory-mcp/releases/tag/v3.2.0) · 2026-12
- [AutonomousAgent — phase1.0.1-accepted](https://github.com/Manzela/AutonomousAgent/releases/tag/phase1.0.1-accepted) · 2026-05
- [Antigravity-OS — v1.2.0: Dreaming Module — Self-Improvement for Any LLM](https://github.com/Manzela/Antigravity-OS/releases/tag/v1.2.0) · 2026-05
<!--END_SECTION:releases-->

</td><td valign="top" width="50%">

**Recent writing**
<!--START_SECTION:writing-->
- [A Playbook for Anti-Drifting in Autonomous Agent Workforce Workflows](https://medium.com/@manzela/a-playbook-for-anti-drifting-in-autonomous-agent-workforce-workflows-072e50bae70d) · Nov 2026
- [The Physical-Context Flywheel](https://medium.com/kairi-ai/the-physical-context-flywheel-4964b6e45115) · Nov 2025
- [Epiphany](https://medium.com/@manzela/epiphany-7d7c9f4dd857) · Nov 2025
- [Generative Engine Optimization (GEO): Strategic Implementation and Advanced Tactics](https://medium.com/@manzela/generative-engine-optimization-geo-strategic-implementation-and-advanced-tactics-f112e4dbbd3b) · Jun 2025
<!--END_SECTION:writing-->

</td></tr></table>

<p>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="profile/divider-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="profile/divider-light.svg">
    <img src="profile/divider-light.svg" width="840" alt="">
  </picture>
</p>

I build retail AI products at Nexite during the day and open-source tools at night. If you want to compare notes, email me at **[danielq1603@gmail.com](mailto:danielq1603@gmail.com)** or reach me on [LinkedIn](https://linkedin.com/in/manzela).

<details>
<summary>How this page stays up to date</summary>

<br>

A nightly workflow ([profile-refresh.yml](https://github.com/Manzela/Manzela/blob/main/.github/workflows/profile-refresh.yml)) updates the charts, releases, essays, and status dots above. A weekly workflow ([verify-claims.yml](https://github.com/Manzela/Manzela/blob/main/.github/workflows/verify-claims.yml)) clones each public repo fresh to verify the test and package counts below—marking anything it can't reproduce as stale instead of guessing.

<!--START_SECTION:claims-->
| Claim | Value | Derived by | Verified |
|---|---:|---|---|
| Companion CLI package ([alwayson-memory-mcp](https://github.com/Manzela/alwayson-memory-mcp)) | v3.2.0 · 0 runtime deps | `version` & `dependencies` in `package.json`, fresh clone | 2026-12-07 |
| CLI test cases ([alwayson-memory-mcp](https://github.com/Manzela/alwayson-memory-mcp)) | 14 in 1 file | `test(`/`it(` count across `*.test.*`, fresh clone | 2026-12-07 |
| Z3 formal assertions ([Agentic-Driven-SDLC](https://github.com/Manzela/Agentic-Driven-SDLC)) | 34 | `check(` calls in `verification/formal_verification_merged.py`, fresh clone | 2026-12-07 |
| Test functions ([Agentic-Driven-SDLC](https://github.com/Manzela/Agentic-Driven-SDLC)) | 643 in 71 files | `def test_` count across `*.py`, fresh clone | 2026-12-07 |
| Test cases ([workforce-observability](https://github.com/Manzela/workforce-observability)) | 275 in 17 files | `test(`/`it(` count across `*.test.*`, fresh clone | 2026-12-07 |
| Test functions ([AutonomousAgent](https://github.com/Manzela/AutonomousAgent)) | 2,011 in 198 files | `def test_` count across `*.py`, fresh clone | 2026-12-07 |
| Test functions ([Antigravity-OS](https://github.com/Manzela/Antigravity-OS)) | 133 in 9 files | `def test_` count across `*.py`, fresh clone | 2026-12-07 |
| Constitution rules ([Antigravity-OS](https://github.com/Manzela/Antigravity-OS)) | 9 | count of `templates/rules/*.md`, fresh clone | 2026-12-07 |
| Test functions ([agent-dag-pipeline](https://github.com/Manzela/agent-dag-pipeline)) | 61 in 4 files | `def test_` count across `*.py`, fresh clone | 2026-12-07 |
| O·R·A·V gate thresholds ([agent-dag-pipeline](https://github.com/Manzela/agent-dag-pipeline)) | 0.6 / 0.7 / 0.8 / 0.6 | constants in `agent_dag/config.py`, fresh clone | 2026-12-07 |
| Documented failure modes, forensic runbook ([gemma4-vllm-deployment](https://github.com/Manzela/gemma4-vllm-deployment)) | 19 | numbered `###` sections in `docs/FORENSIC_RUNBOOK.md`, fresh clone | 2026-12-07 |
| JSON-LD schema generator, lines ([WP-Multisite](https://github.com/Manzela/WP-Multisite)) | 1,057 | line count of `SchemaServiceProvider.php`, fresh clone | 2026-12-07 |
<!--END_SECTION:claims-->

</details>

<sub>Last sync: <!--START_SECTION:stamp-->2026-12-06<!--END_SECTION:stamp--> · Tel Aviv</sub>
