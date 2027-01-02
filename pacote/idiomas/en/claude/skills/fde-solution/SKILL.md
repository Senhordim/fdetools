---
name: fde-solution
description: Designs the technical solution for the client's environment, with options, a delivery plan and a rollback. Use for "how do we solve this", architecture, integration, PoC design or an implementation plan.
---

1. Read `projeto.md`, `.fdetools/registros/documentos/scope.md` (or `escopo.md`, in a project that used to be in Portuguese) and the decisions. If no success metric is defined, say so and suggest `/fde-scope`; go on if the person wants to.
2. If there is client code, use `fde-investigador` to find out how the flow works today and which conventions to follow.
3. Present two or three real options, including the simplest, which may be configuration or process, with no code. Compare time to first use, risk, operation after the FDE leaves and reversibility. Recommend one and wait for the choice.
4. Write `.fdetools/registros/documentos/solution.md`:
   - Decision and reason
   - Current and new flow (a text diagram, if it helps)
   - Data and access: what goes in, what comes out, where it is stored
   - Expected failures and what happens in each one
   - Deliveries in slices, each one demonstrable, with the riskiest assumption first
   - How to validate it with the metric in the scope
   - How to roll back
   - Who operates it afterwards
5. Bring in `fde-cetico`. Fix what holds up and show the person what is still open.
6. Record the decision and the actions.

To implement, offer to delegate to the `build` squad (`/fde-squad`): it codes, tests and reviews in an isolated copy and delivers a branch. If the person prefers to do it in the conversation, use a separate branch and follow the repository's conventions, with tests.
