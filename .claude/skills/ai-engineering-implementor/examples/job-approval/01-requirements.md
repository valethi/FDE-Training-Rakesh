# Example, part 1: What the user supplied

> Please add approval to our jobs service. The spec extract is below, signed off by Priya Nair, Operations Director.

| ID | Requirement |
|---|---|
| FR-APR-01 | While a non-emergency job costing more than £500 has not been approved by the Operations Director, the system shall hold the job from starting. |
| FR-APR-02 | When an emergency job costs more than £500, the system shall list it for the Operations Director's review. |
| FR-APR-03 | The system shall record who approved a job, and when. |

**Acceptance criteria**

- **AC-1** Given a non-emergency job costing £500.01 that has not been approved, when a coordinator starts it, then it is refused and stays held.
- **AC-2** Given a non-emergency job costing exactly £500, when a coordinator starts it, then it starts.
- **AC-3** Given an emergency job costing £500.01, when a coordinator starts it, then it starts, and the Operations Director sees it listed for review.
- **AC-4** Given a held job, when the Operations Director approves it, then it can start, and who approved it and when is recorded.
- **AC-5** Given a held job, when a coordinator tries to approve it, then it is refused.
