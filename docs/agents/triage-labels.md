# Triage Labels

The skills speak in terms of five canonical triage roles. This file maps those roles to the actual label strings used in this repo's issue tracker.

| Label in mattpocock/skills | Label in our tracker | Meaning                                  |
| -------------------------- | -------------------- | ---------------------------------------- |
| `needs-triage`             | `needs-triage`       | Maintainer needs to evaluate this issue  |
| `needs-info`               | `needs-info`         | Waiting on reporter for more information |
| `ready-for-agent`          | `ready-for-agent`    | Fully specified, ready for an AFK agent  |
| `ready-for-human`          | `ready-for-human`    | Requires human implementation            |
| `wontfix`                  | `wontfix`            | Will not be actioned                     |

When a skill mentions a role (e.g. "apply the AFK-ready triage label"), use the corresponding label string from this table.

Edit the "Label in our tracker" column to match whatever vocabulary you actually use.

## Auto-triage

`.github/workflows/opencode-triage.yml` triages every newly opened issue from the repository owner. It applies one category label (`bug` or `enhancement`) and one state label, `needs-triage` or `needs-info`; moving an issue to `ready-for-agent`, `ready-for-human` or `wontfix` is the human's call.

Prepared tickets are not triaged again. An issue opened with `ready-for-agent` or `ready-for-human` already set skips the workflow, and issues that `to-spec` and `to-tickets` publish through `GITHUB_TOKEN` never start it. When you create a ticket by hand, add `ready-for-agent` or `ready-for-human` at creation if it needs no triage.
