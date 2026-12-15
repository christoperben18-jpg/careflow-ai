# Five-minute local interview walkthrough

Start with `python dev.py demo-init`, build once with `npm.cmd --prefix apps/web run build`, then run `python dev.py demo-start`. The app uses the isolated `careflow_interview_demo` PostgreSQL database and `.local/demo_blobs`. The original `careflow` database is not modified. Sign in as `admin@north.test` using the private DEMO_PASSWORD in .env. Keep credentials off screen.

Reset only after stopping the demo app with Ctrl+C. Run `python dev.py demo-reset --confirm-careflow-interview-demo`. The command refuses a remote URL, any database name other than `careflow_interview_demo`, an unmarked database and a missing confirmation flag. It drops and recreates only the marked demo database. It does not erase old demo blob files, which become unreferenced. Do not use the regression browser scripts against a presentation database after resetting. They intentionally add test records.

| Time | Interaction | Expected visible result |
| --- | --- | --- |
| 0:00–0:30 | Sign in and show Overview | Two synthetic organizations are seeded. North's document mix and activity come from the database |
| 0:30–1:00 | Open Patients, then Alex Morgan | Patient 360 shows approved records, chronology and source documents |
| 1:00–1:45 | Upload fixtures/synthetic/golden.txt with synthetic acknowledgement | Background processing creates a draft. Hemoglobin field shows intentionally injected 12.3 g/dL |
| 1:45–2:15 | Correct the field to 12.8 g/dL and approve | Approved field shows 12.8 g/dL. Explain that the discrepancy is a fixture, not a measured model error |
| 2:15–3:00 | Ask the suggested hemoglobin question and open a citation | Answer includes 12.8 and 13.1 g/dL with dates and page sources. Highlight matches the approved 12.8 source |
| 3:00–3:30 | Ask for blood type | Assistant returns insufficient evidence with no invented value |
| 3:30–4:00 | Generate a record summary | Draft cites approved evidence and flags missing or differing values. Human review remains required |
| 4:00–4:25 | Open FHIR Interoperability and download JSON | Validated patient-scoped R4 subset collection contains sourced resources |
| 4:25–4:45 | Open AI Evaluations and AI Operations | Offline 50-case run and persisted request metadata are visible. Explain development fixture limits |
| 4:45–5:00 | Open Audit logs | Upload, approval and views are traceable. Mention tenant checks and local-only deployment boundary |

The automated capture at `tests/capture_interview.py` exercises this flow at 1440×1000 and stores [16 screens](screenshots/interview/01-login.png) under docs/screenshots/interview. It generates one approved interview lab, one assistant thread, a draft summary and one evaluation run in the isolated database. Reset again for a fresh live presentation if desired.

The current database contains synthetic records from repeated browser tests. The following workflow remains useful, but a clean canonical reset and final browser capture are outstanding. See [release status](M4_RELEASE_REPORT.md). Do not delete existing records for a screenshot.

Start with python dev.py start and sign in at http://127.0.0.1:3000 as admin@north.test with the private DEMO_PASSWORD from .env.

1. Open Alex Morgan in FHIR Interoperability. Inspect references, validate and download the collection. Open an Observation separately.
2. Preview [the example](../fixtures/synthetic/import.json), confirm and inspect Sky River and audit history. A duplicate is rejected.
3. Generate a record summary for Alex. Inspect conflicting values, open a source, deselect one line, save, approve and download versions.
4. Run all cases at k=1. Expand a failed case and review missing sources. Repeat at k=6, compare and export results.
5. Ask the suggested assistant question for Alex. Verify the highlight and match its request ID in AI Operations.

Browser scripts create persistent synthetic records and refresh screenshots. Repeated runs increase event counts. If no evidence is available check worker health and run python dev.py index. For stale import previews validate again. For an active evaluation wait for the running transaction to finish.

# Five-minute M1 walkthrough

1. Sign in as admin@north.test. Show the synthetic banner, database counts and document mix.
2. Open Patients, search Alex Morgan and select N-DEMO-001. Inspect the timeline, approved observations and February report.
3. Confirm the synthetic checkbox and upload fixtures/synthetic/golden.txt. Observe queued or processing followed by the mock draft. Duplicate bytes for one patient are refused. On repeat demonstrations use the pending January laboratory report or a fresh synthetic source.
4. Compare page 1 with the draft. Change Hemoglobin from 12.3 to 12.8, then approve. Show the preserved draft value and reviewer. Return to the patient to inspect the approved record.
5. Open Audit logs, select the decision and show the source. Sign out, then sign in as viewer@south.test to demonstrate read-only access and separate patients.

The smoke script uses a whitespace variant of the fixture for each run, so each run adds one approved document to the North demo. Never use real data.

## M2 continuation

Open Alex Morgan in North and approve the January fixture if needed. Choose **Ask assistant**. Wait for the indexed count to equal the approved count, then start a conversation. Ask for hemoglobin values and dates. Open the January citation, check the highlight and follow the link to the reviewed document. Ask which documents support the answer. Ask for blood type and inspect the abstention. Reload and reopen the saved conversation. Switch to a different patient and verify separation. Show Recent AI operations and the offline evaluation results. The assistant does not interpret measurements.
