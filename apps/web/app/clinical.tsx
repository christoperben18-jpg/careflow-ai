"use client";
import { useEffect, useState } from "react";
import { api } from "./api";

type Person = {
	id: string;
	external_id: string;
	first_name: string;
	last_name: string;
};
type Resource = { id: string; resourceType: string };
type Bundle = { entry: { resource: Resource }[] };
type Transfer = {
	id: string;
	action: string;
	external_id: string;
	resource_type: string;
	total: number;
	created_at: string;
	patient_id: string;
};
type Preview = {
	bundle: Bundle;
	total: number;
	mrn: string;
	digest: string;
	patient_id?: string;
};
const stamp = (date: string) => new Date(date).toLocaleString();
function saveJson(data: unknown, name: string) {
	const url = URL.createObjectURL(
		new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
	);
	const link = document.createElement("a");
	link.href = url;
	link.download = name;
	link.click();
	setTimeout(() => URL.revokeObjectURL(url), 5000);
}
function useAction() {
	const [busy, setBusy] = useState(false);
	const [error, fail] = useState("");
	async function act(task: () => Promise<void>) {
		setBusy(true);
		fail("");
		try {
			await task();
		} catch (e) {
			fail((e as Error).message);
		} finally {
			setBusy(false);
		}
	}
	return {
		busy,
		act,
		notice: busy ? (
			<p role="status">Working…</p>
		) : error ? (
			<p role="alert">{error}</p>
		) : null,
	};
}
function useLoad<T>(path: string) {
	const [data, set] = useState<T>();
	const [error, fail] = useState("");
	const [revision, refresh] = useState(0);
	useEffect(() => {
		let active = revision >= 0;
		set(undefined);
		fail("");
		if (path)
			api<T>(path)
				.then((d) => {
					if (active) set(d);
				})
				.catch((e) => {
					if (active) fail(e.message);
				});
		return () => {
			active = false;
		};
	}, [path, revision]);
	return {
		data,
		refresh: () => refresh((n) => n + 1),
		notice: error ? (
			<p role="alert">{error}</p>
		) : path && !data ? (
			<p>Loading…</p>
		) : null,
	};
}
function Json({ value }: { value: unknown }) {
	return <pre className="json">{JSON.stringify(value, null, 2)}</pre>;
}
export function Clinical({ view, id }: { view: string; id: string }) {
	const [people, setPeople] = useState<Person[]>([]);
	const [failure, fail] = useState("");
	useEffect(() => {
		let current = true;
		async function load() {
			const all: Person[] = [];
			for (let page = 1; current; page++) {
				const list = await api<{ items: Person[]; total: number }>(
					`patients?limit=100&page=${page}`,
				);
				all.push(...list.items);
				if (!list.items.length || all.length >= list.total) break;
			}
			if (current) setPeople(all);
		}
		load().catch((e) => fail(e.message));
		return () => {
			current = false;
		};
	}, []);
	const selected = people.find((p) => p.id === id);
	return (
		<>
			<section className="line context">
				<label>
					Patient context
					<select
						value={selected?.id || ""}
						onChange={(e) => {
							location.hash = `${view}/${e.target.value}`;
						}}
					>
						<option value="">Choose a patient</option>
						{people.map((p) => (
							<option key={p.id} value={p.id}>
								{p.first_name} {p.last_name} · {p.external_id}
							</option>
						))}
					</select>
				</label>
				{selected && <a href={`#patient/${id}`}>View patient record →</a>}
				<small>Synthetic workspace · Human verification required</small>
			</section>
			{failure && <p role="alert">{failure}</p>}
			{view === "FHIR Interoperability" ? (
				<TransferPanel id={selected?.id || ""} />
			) : selected ? (
				<Summaries id={id} />
			) : (
				<section>Select a patient to generate or review a summary.</section>
			)}
		</>
	);
}
function TransferPanel({ id }: { id: string }) {
	const { act, notice, busy } = useAction();
	const path = id ? `patients/${id}/fhir` : "";
	const bundle = useLoad<Bundle>(path);
	const history = useLoad<Transfer[]>("fhir/history");
	const [choice, select] = useState("");
	const [resource, load] = useState<unknown>();
	const [preview, show] = useState<Preview>();
	const [ack, confirm] = useState(false);
	const [file, setFile] = useState<File>();
	const items = bundle.data?.entry.map((e) => e.resource) || [];
	const chosen = items.find((r) => `${r.resourceType}/${r.id}` === choice);
	const request = (commit: boolean) =>
		act(async () => {
			if (
				!file ||
				file.size > 1048576 ||
				!file.name.toLowerCase().endsWith(".json")
			)
				throw Error("Select a JSON file up to 1 MiB");
			const raw = commit ? resource : JSON.parse(await file.text());
			const result = await api<Preview>("fhir/import", {
				resource: raw,
				synthetic: ack,
				confirm: commit,
				digest: preview?.digest,
			});
			load(raw);
			show(result);
			if (commit) history.refresh();
		});
	return (
		<>
			<div className="split">
				<section>
					<h2>R4 collection</h2>
					<p>
						Patient, Encounter, Observation, MedicationStatement, Condition,
						AllergyIntolerance and DocumentReference
					</p>
					{bundle.notice}
					{bundle.data ? (
						<>
							<span className="badge approved">
								Subset validated · {items.length} resources
							</span>
							<label>
								Export selection
								<select value={choice} onChange={(e) => select(e.target.value)}>
									<option value="">Complete Bundle</option>
									{items.map((r) => (
										<option key={r.id} value={`${r.resourceType}/${r.id}`}>
											{r.resourceType} · {r.id.slice(0, 8)}
										</option>
									))}
								</select>
							</label>
							<Json value={chosen || bundle.data} />
							<button
								type="button"
								disabled={busy}
								onClick={() =>
									act(async () => {
										const data = await api(
											`${path}?download=true&resource=${encodeURIComponent(choice)}`,
										);
										saveJson(data, `${chosen?.resourceType || "Bundle"}.json`);
										history.refresh();
									})
								}
							>
								Download FHIR JSON
							</button>
						</>
					) : (
						<small>Select a patient to validate and export their record.</small>
					)}
				</section>
				<section>
					<h2>Import a synthetic record</h2>
					<p>
						Upload a Patient or a collection Bundle for a new patient. Existing
						identifiers are protected.
					</p>
					<label>
						FHIR JSON · 1 MiB maximum
						<input
							type="file"
							accept=".json"
							onChange={(e) => {
								setFile(e.target.files?.[0]);
								show(undefined);
								confirm(false);
							}}
						/>
					</label>
					<p>
						<label>
							<input
								type="checkbox"
								checked={ack}
								onChange={(e) => confirm(e.target.checked)}
							/>{" "}
							I confirm the file contains only synthetic data
						</label>
					</p>
					<button
						type="button"
						disabled={busy || !ack || !file}
						onClick={() => request(false)}
					>
						Validate & preview
					</button>
					{notice}
					{preview && (
						<>
							<p>
								{preview.patient_id ? "Imported" : "Validated"} · {preview.mrn}{" "}
								· {preview.total} resources
							</p>
							<Json value={preview.bundle} />
							{preview.patient_id ? (
								<a href={`#patient/${preview.patient_id}`}>
									Inspect imported patient →
								</a>
							) : (
								<button
									type="button"
									disabled={!ack || busy}
									onClick={() => request(true)}
								>
									Confirm import
								</button>
							)}
						</>
					)}
				</section>
			</div>
			<section>
				<h2>Integration history</h2>
				{history.notice}
				<div className="scroll">
					<table>
						<thead>
							<tr>
								<th>Patient</th>
								<th>Action</th>
								<th>Resource</th>
								<th>Count</th>
								<th>Time</th>
							</tr>
						</thead>
						<tbody>
							{history.data?.map((e) => (
								<tr key={e.id}>
									<td>
										<a href={`#FHIR Interoperability/${e.patient_id}`}>
											{e.external_id}
										</a>
									</td>
									<td>{e.action}</td>
									<td>{e.resource_type}</td>
									<td>{e.total}</td>
									<td>{stamp(e.created_at)}</td>
								</tr>
							))}
						</tbody>
					</table>
				</div>
				{!history.data?.length && <small>No transfers yet.</small>}
			</section>
		</>
	);
}
type Line = {
	position: number;
	document_id: string;
	filename: string;
	page: number;
	section: string;
	quote: string;
	when: string;
};
type Version = {
	version: number;
	actor: string;
	action: string;
	created_at: string;
	reason: string;
	content: { lines: Line[]; missing: string[]; conflicts: string[] };
};
type Summary = {
	id: string;
	kind: string;
	status: string;
	version: number;
	created_at: string;
	model: string;
	versions: Version[];
};
function Summaries({ id }: { id: string }) {
	const base = `patients/${id}`;
	const list = useLoad<Summary[]>(`${base}/summaries`);
	const docs = useLoad<{ items: { id: string; filename: string }[] }>(
		`documents?patient_id=${id}&status=approved&limit=100`,
	);
	const [kind, choose] = useState("record");
	const [doc, pick] = useState("");
	const [key, select] = useState("");
	const { notice, act, busy } = useAction();
	return (
		<>
			<section className="line">
				<label>
					Summary type
					<select value={kind} onChange={(e) => choose(e.target.value)}>
						{[
							"record",
							"encounter",
							"document",
							"medication",
							"laboratory",
							"follow-up",
							"SOAP",
						].map((k) => (
							<option key={k}>{k}</option>
						))}
					</select>
				</label>
				{kind === "document" && (
					<label>
						Approved source
						<select value={doc} onChange={(e) => pick(e.target.value)}>
							<option value="">Choose a document</option>
							{docs.data?.items.map((d) => (
								<option key={d.id} value={d.id}>
									{d.filename}
								</option>
							))}
						</select>
					</label>
				)}
				<button
					type="button"
					disabled={busy || (kind === "document" && !doc)}
					onClick={() =>
						act(async () => {
							const result = await api<{ id: string }>(`${base}/summary`, {
								kind,
								document_id: kind === "document" ? doc : null,
							});
							select(result.id);
							list.refresh();
						})
					}
				>
					Generate draft
				</button>
			</section>
			{notice}
			{docs.notice}
			{list.notice}
			<div className="ragGrid">
				<section className="threads">
					<h2>Summary history</h2>
					{list.data?.map((s) => (
						<button
							key={s.id}
							type="button"
							className="thread"
							aria-pressed={key === s.id}
							onClick={() => select(s.id)}
						>
							{s.kind} · {s.status}
							<small>{stamp(s.created_at)}</small>
						</button>
					))}
					{!list.data?.length && <p>No summaries yet.</p>}
				</section>
				{key ? (
					<Review key={key} id={key} refresh={list.refresh} />
				) : (
					<section>
						Choose a summary or generate a new draft from approved sources.
					</section>
				)}
			</div>
		</>
	);
}
function Review({ id, refresh }: { id: string; refresh: () => void }) {
	const path = `summaries/${id}`;
	const detail = useLoad<Summary>(path);
	const [version, select] = useState(0);
	const [positions, edit] = useState<number[]>();
	const [reason, set] = useState("");
	const [source, inspect] = useState<{ text: string; line: Line }>();
	const { busy, act, notice } = useAction();
	const summary = detail.data;
	if (!summary) return detail.notice;
	const current = summary.versions[version];
	const editable = summary.status === "draft" && version === 0;
	const chosen = positions ?? current.content.lines.map((l) => l.position);
	const lines = editable
		? summary.versions[summary.versions.length - 1].content.lines
		: current.content.lines;
	const at = source?.text.indexOf(source.line.quote) ?? 0;
	const submit = (action: string) =>
		act(async () => {
			await api(`${path}/review`, {
				expected_version: summary.version,
				action,
				positions: action === "edited" ? chosen : null,
				reason: action === "rejected" ? reason : null,
			});
			select(0);
			edit(undefined);
			refresh();
			detail.refresh();
		});
	return (
		<section>
			<div className="line">
				<h2>
					{summary.kind} · {current.action}
				</h2>
				<button
					className="secondary"
					type="button"
					onClick={() => saveJson(summary, "summary.json")}
				>
					Download history
				</button>
			</div>
			<small>
				AI-generated draft · Offline · {summary.model} ·{" "}
				{stamp(summary.created_at)}
			</small>
			<label>
				Version history
				<select
					value={version}
					onChange={(e) => {
						select(Number(e.target.value));
						edit(undefined);
						inspect(undefined);
					}}
				>
					{summary.versions.map((v, i) => (
						<option key={v.version} value={i}>
							v{v.version} · {v.action} · {v.actor} · {stamp(v.created_at)}
						</option>
					))}
				</select>
			</label>
			{current.reason && <p>{current.reason}</p>}
			{current.content.conflicts.map((k) => (
				<p className="warning" key={k}>
					Sources differ · {k}
				</p>
			))}
			{current.content.missing.length > 0 && (
				<p>
					No supported evidence in selection ·{" "}
					{current.content.missing.join(", ")}
				</p>
			)}
			{editable && (
				<small>
					Select the source lines to keep, then save edits before approval.
				</small>
			)}
			{notice}
			{Array.from(new Set(lines.map((l) => l.section))).map((section) => (
				<div key={section}>
					<h3>{section}</h3>
					{lines
						.filter((l) => l.section === section)
						.map((l) => (
							<div className="event" key={l.position}>
								<span>
									{editable && (
										<input
											type="checkbox"
											aria-label={l.quote}
											checked={chosen.includes(l.position)}
											onChange={(e) =>
												edit(
													e.target.checked
														? [...chosen, l.position]
														: chosen.filter((n) => n !== l.position),
												)
											}
										/>
									)}{" "}
									{l.when || "Undated"} · {l.quote}
								</span>
								<button
									className="sourceLink"
									type="button"
									onClick={() =>
										act(async () => {
											const pages = await api<
												{ content: string; page_number: number }[]
											>(`documents/${l.document_id}/pages`);
											const text = pages.find(
												(p) => p.page_number === l.page,
											)?.content;
											if (!text?.includes(l.quote))
												throw Error("Source unavailable");
											inspect({ line: l, text });
										})
									}
								>
									{l.filename} · p. {l.page}
								</button>
								{source?.line === l && (
									<details open>
										<summary>Source preview</summary>
										<pre>
											{source.text.slice(0, at)}
											<mark>{l.quote}</mark>
											{source.text.slice(at + l.quote.length)}
										</pre>
									</details>
								)}
							</div>
						))}
				</div>
			))}
			{editable && (
				<>
					<label>
						Rejection reason
						<input
							value={reason}
							maxLength={300}
							onChange={(e) => set(e.target.value)}
						/>
					</label>
					<div className="line">
						<button
							className="secondary"
							type="button"
							disabled={!reason.trim() || busy}
							onClick={() => submit("rejected")}
						>
							Reject summary
						</button>
						<button
							type="button"
							disabled={!positions || !chosen.length || busy}
							onClick={() => submit("edited")}
						>
							Save edits
						</button>
						<button
							type="button"
							disabled={!!positions || busy}
							onClick={() => submit("approved")}
						>
							Approve summary
						</button>
					</div>
				</>
			)}
		</section>
	);
}

type Case = {
	id: number;
	question: string;
	expected: string | string[];
	actual: string;
	passed: boolean;
	failure?: string;
	evidence: { source: string; quote: string }[];
};
type Metrics = {
	correct: number;
	cases: number;
	version: string;
	mode: string;
	model: string;
	details: Case[];
	recall: number[];
	precision: number[];
	citation_validity: number[];
	support: number[];
	required_facts: number[];
	abstention_agreement: number;
	median_ms: number;
	p95_ms: number;
	mean_ms: number;
};
type Run = {
	id: string;
	metrics: Metrics;
	results: Metrics;
	created_at: string;
	dataset: string;
	config: { k: number; method: string };
	duration_ms: number;
};
function Scores({ metrics: m }: { metrics: Metrics }) {
	const groups: [string, number[]][] = [
		["Expected answer", [m.correct, m.cases]],
		["Recall", m.recall],
		["Precision", m.precision],
		["Required facts", m.required_facts],
		["Citations", m.citation_validity],
		["Evidence support", m.support],
		["Abstention", [m.abstention_agreement, m.cases]],
	];
	return (
		<>
			{groups.map(([name, [n, d]]) => (
				<div className="bar score" key={name}>
					<span>{name}</span>
					{d ? (
						<meter aria-label={name} max={d} value={n} />
					) : (
						<span>Unavailable</span>
					)}
					<b>
						{n}/{d}
					</b>
				</div>
			))}
			<p>
				Median {m.median_ms.toFixed(2)} ms · P95 {m.p95_ms.toFixed(2)} ms
			</p>
		</>
	);
}
export function Evaluations() {
	const history = useLoad<Run[]>("evaluations");
	const [selected, pick] = useState("");
	const [compare, against] = useState("");
	const [failed, filter] = useState(false);
	const [dataset, choose] = useState("all");
	const [method, setMethod] = useState("fixture");
	const [k, setK] = useState(6);
	const { notice, act, busy } = useAction();
	const result = useLoad<Run>(selected ? `evaluations/${selected}` : "");
	const m = result.data?.results;
	const other = history.data?.find((r) => r.id === compare);
	const options = history.data?.map((r) => (
		<option key={r.id} value={r.id}>
			{stamp(r.created_at)} · {r.dataset} · {r.config.method} · k={r.config.k} ·{" "}
			{r.id.slice(0, 8)}
		</option>
	));
	return (
		<>
			<section>
				<h2>Offline evaluation</h2>
				<p>
					Deterministic synthetic checks. These scores measure fixture behavior
					only. Live provider · Not evaluated.
				</p>
				<div className="line">
					<label>
						Dataset
						<select value={dataset} onChange={(e) => choose(e.target.value)}>
							<option value="all">Complete suite</option>
							<option value="offline">Development</option>
							<option value="challenge">Challenge</option>
						</select>
					</label>
					<label>
						Retrieval
						<select value={method} onChange={(e) => setMethod(e.target.value)}>
							{["fixture", "keyword", "hybrid", "vector"].map((v) => (
								<option key={v}>{v}</option>
							))}
						</select>
					</label>
					<label>
						Top k
						<input
							type="number"
							min="1"
							max="8"
							value={k}
							onChange={(e) => setK(Number(e.target.value))}
						/>
					</label>
					<button
						type="button"
						disabled={busy}
						onClick={() =>
							act(async () => {
								const run = await api<{ id: string }>("evaluations/run", {
									dataset,
									k,
									method,
								});
								history.refresh();
								pick(run.id);
								filter(false);
							})
						}
					>
						Run evaluation
					</button>
				</div>
				{notice}
			</section>
			{history.notice}
			<section>
				<div className="line">
					<label>
						Selected run
						<select value={selected} onChange={(e) => pick(e.target.value)}>
							<option value="">Select from run history</option>
							{options}
						</select>
					</label>
					<label>
						Compare with
						<select value={compare} onChange={(e) => against(e.target.value)}>
							<option value="">No comparison</option>
							{options}
						</select>
					</label>
				</div>
			</section>
			{result.notice}
			{m && result.data && (
				<>
					<section>
						<div className="line">
							<h2>
								{m.correct} passed · {m.cases - m.correct} failed
							</h2>
							<button
								className="secondary"
								type="button"
								onClick={() => saveJson(result.data, "evaluation.json")}
							>
								Export results
							</button>
						</div>
						<p>
							{m.mode} · {m.model} · Dataset {m.version.slice(0, 10)} ·{" "}
							{result.data.duration_ms.toFixed(2)} ms total
						</p>
						<div className={other ? "split" : ""}>
							<div>
								<h3>Run {selected.slice(0, 8)}</h3>
								<Scores metrics={m} />
							</div>
							{other && (
								<div>
									<h3>Run {other.id.slice(0, 8)}</h3>
									<Scores metrics={other.metrics} />
								</div>
							)}
						</div>
						<details>
							<summary>Safety, latency and configuration</summary>
							<Json value={{ ...m, details: undefined }} />
						</details>
					</section>
					<section>
						<div className="line">
							<h2>Case results</h2>
							<label>
								<input
									type="checkbox"
									checked={failed}
									onChange={(e) => filter(e.target.checked)}
								/>{" "}
								Failed cases only
							</label>
						</div>
						{m.details
							.filter((c) => !failed || !c.passed)
							.map((c) => (
								<details key={c.id}>
									<summary>
										<span
											className={c.passed ? "badge approved" : "badge failed"}
										>
											{c.passed ? "Pass" : "Fail"}
										</span>{" "}
										{c.id} · {c.question}
									</summary>
									<p>{c.failure}</p>
									<h3>Expected</h3>
									<Json value={c.expected} />
									<h3>Actual</h3>
									<pre>{c.actual}</pre>
									<h3>Evidence</h3>
									<Json value={c.evidence} />
								</details>
							))}
						{failed && m.cases === m.correct && (
							<p>No failed cases in this run.</p>
						)}
					</section>
				</>
			)}
		</>
	);
}
type OperationsData = {
	total: number;
	statuses: Record<string, number>;
	providers: Record<string, number>;
	models: Record<string, number>;
	latency: Record<string, number | null>;
	tokens: Record<string, number | null>;
	cost: number | null;
	chunks: number | null;
	citations: number | null;
	failures: Record<string, number>;
	indexes: { status: string; n: number; retries: number }[];
	recent: {
		id: string;
		operation: string;
		created_at: string;
		chunks: number;
		m: {
			status: string;
			mode: string;
			model: string;
			duration_ms: number;
			citations?: number;
		};
	}[];
};
function Distribution({ values }: { values: Record<string, number> }) {
	const max = Math.max(...Object.values(values), 1);
	return (
		<>
			{Object.entries(values).map(([k, v]) => (
				<div className="bar score" key={k}>
					<span>{k}</span>
					<meter aria-label={k} value={v} max={max} />
					<b>{v}</b>
				</div>
			))}
		</>
	);
}
export function Operations() {
	const [params, set] = useState("");
	const {
		data: d,
		notice,
		refresh,
	} = useLoad<OperationsData>(`metrics/ai?${params}`);
	return (
		<>
			<section>
				<form
					className="line"
					onSubmit={(e) => {
						e.preventDefault();
						const fields = new URLSearchParams();
						new FormData(e.currentTarget).forEach((v, k) => {
							if (v) fields.set(k, String(v));
						});
						set(fields.toString());
						refresh();
					}}
				>
					<label>
						Start UTC
						<input type="date" name="start" />
					</label>
					<label>
						End UTC
						<input type="date" name="end" />
					</label>
					<label>
						Model
						<input name="model" placeholder="Exact ID" />
					</label>
					{Object.entries({
						operation: ["assistant", "summary"],
						provider: ["offline", "openai"],
						status: [
							"answered",
							"generated",
							"unsupported_request",
							"insufficient_evidence",
							"processing_failure",
						],
					}).map(([name, options]) => (
						<label key={name}>
							{name}
							<select name={name}>
								<option value="">All</option>
								{options.map((v) => (
									<option key={v}>{v}</option>
								))}
							</select>
						</label>
					))}
					<button type="submit">Apply filters</button>
				</form>
			</section>
			{notice}
			{d && (
				<>
					<div className="metrics">
						{Object.entries({
							Requests: d.total,
							Successful:
								(d.statuses.answered || 0) + (d.statuses.generated || 0),
							Abstentions:
								(d.statuses.insufficient_evidence || 0) +
								(d.statuses.unsupported_request || 0),
							Failed: d.statuses.processing_failure || 0,
							Citations: d.citations,
							Chunks: d.chunks,
						}).map(([k, v]) => (
							<section key={k}>
								<small>{k}</small>
								<strong>{v ?? "—"}</strong>
							</section>
						))}
					</div>
					<div className="split">
						<section>
							<h2>Providers and models</h2>
							<Distribution values={d.providers} />
							<Distribution values={d.models} />
							<h3>Failure categories</h3>
							{Object.keys(d.failures).length ? (
								<Distribution values={d.failures} />
							) : (
								<p>No failures recorded</p>
							)}
						</section>
						<section>
							<h2>Average duration</h2>
							{Object.entries(d.latency).map(([k, v]) => (
								<p key={k}>
									{k.replace("_ms", "")} ·{" "}
									{v === null ? "Unavailable" : `${v} ms`}
								</p>
							))}
							<h3>Reported tokens</h3>
							{Object.entries(d.tokens).map(([k, v]) => (
								<small key={k}>
									{k} · {v ?? "Unavailable"}
								</small>
							))}
							<p>Estimated USD · {d.cost ?? "Unavailable"}</p>
						</section>
					</div>
					<section>
						<h2>Current organization index</h2>
						{d.indexes.map((i) => (
							<p key={i.status}>
								{i.status} · {i.n} documents · {i.retries} retries
							</p>
						))}
					</section>
					<section>
						<h2>Recent operations</h2>
						<div className="scroll">
							<table>
								<thead>
									<tr>
										{[
											"Time",
											"Request",
											"Operation",
											"Model",
											"Status",
											"Chunks",
											"Citations",
											"Latency",
										].map((h) => (
											<th key={h}>{h}</th>
										))}
									</tr>
								</thead>
								<tbody>
									{d.recent.map((r) => (
										<tr key={r.id}>
											<td>{stamp(r.created_at)}</td>
											<td>{r.id.slice(0, 8)}</td>
											<td>{r.operation}</td>
											<td>{r.m.model}</td>
											<td>{r.m.status}</td>
											<td>{r.chunks ?? "—"}</td>
											<td>{r.m.citations ?? "—"}</td>
											<td>{r.m.duration_ms.toFixed(2)} ms</td>
										</tr>
									))}
								</tbody>
							</table>
						</div>
						{!d.total && <p>No matching requests.</p>}
					</section>
				</>
			)}
		</>
	);
}
