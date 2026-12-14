# Five-minute M1 walkthrough

1. Sign in as admin@north.test. Show the synthetic banner, database counts and document mix.
2. Open Patients, search Alex Morgan and select N-DEMO-001. Inspect the timeline, approved observations and February report.
3. Confirm the synthetic checkbox and upload fixtures/synthetic/golden.txt. Observe queued or processing followed by the mock draft. Duplicate bytes for one patient are refused. On repeat demonstrations use the pending January laboratory report or a fresh synthetic source.
4. Compare page 1 with the draft. Change Hemoglobin from 12.3 to 12.8, then approve. Show the preserved draft value and reviewer. Return to the patient to inspect the approved record.
5. Open Audit logs, select the decision and show the source. Sign out, then sign in as viewer@south.test to demonstrate read-only access and separate patients.

The smoke script uses a whitespace variant of the fixture for each run, so each run adds one approved document to the North demo. Never use real data.

## M2 continuation

Open Alex Morgan in North and approve the January fixture if needed. Choose **Ask assistant**. Wait for the indexed count to equal the approved count, then start a conversation. Ask for hemoglobin values and dates. Open the January citation, check the highlight and follow the link to the reviewed document. Ask which documents support the answer. Ask for blood type and inspect the abstention. Reload and reopen the saved conversation. Switch to a different patient and verify separation. Show Recent AI operations and the offline evaluation results. The assistant does not interpret measurements.
