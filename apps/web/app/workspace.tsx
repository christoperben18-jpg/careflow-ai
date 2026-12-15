"use client";
import { Clinical, Evaluations, Operations } from "./clinical";
import Assistant from "./assistant";
import Financial from "./financial";
import { api } from "./api";
import { useState, useEffect, type FormEvent } from "react";
type User = { role: string; email: string; name: string; tenant_id: string };
type Fact = {
	kind: string;
	name: string;
	value: string;
	unit?: string;
	quote: string;
	page: number;
	effective_date?: string;
};
type Patient = {
	id: string;
	external_id: string;
	first_name: string;
	last_name: string;
	birth_date: string;
	demographic?: string;
	contact?: string;
	created_at: string;
	updated_at: string;
	approved: { field: Fact; document_id: string }[];
};
type Doc = {
	id: string;
	filename: string;
	patient: string;
	patient_id: string;
	external_id: string;
	status: string;
	created_at: string;
	document_type?: string;
	warnings?: string[];
	version: number;
	bytes: number;
	pages: { page_number: number; content: string }[];
	jobs: {
		attempt: number;
		status: string;
		error?: string;
		created_at: string;
	}[];
	run?: {
		output_json: { fields: Fact[] };
		corrected_json?: { fields: Fact[] };
		reviewer?: string;
		reviewed_at: string;
		reason?: string;
		model: string;
		latency_ms: number;
	};
};
type EventRow = {
	action: string;
	actor: string;
	patient: string;
	patient_id: string;
	created_at: string;
	target_id: string;
	target_type: string;
};
type List<T> = { items: T[]; total: number };
type Summary = {
	counts: Record<string, number>;
	types: { label: string; n: number }[];
	recent: Doc[];
	activity: EventRow[];
};
const labels: Record<string, string> = {
	patients: "Patients",
	documents: "Documents",
	processing: "In progress",
	pending: "Needs review",
	approved: "Approved",
	failed: "Failed jobs",
};
const links = [
	"Overview",
	"Patients",
	"Documents",
	"Review queue",
	"Audit logs",
	"Organization settings",
	"Profile",
	"Assistant",
	"Clinical Summaries",
	"FHIR Interoperability",
	"AI Evaluations",
	"AI Operations",
	"Financial Intelligence",
];
const paths = [
	"M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
	"M15 21v-2a5 5 0 0 0-5-5H7a5 5 0 0 0-5 5v2 M12.5 7a4 4 0 1 1-8 0a4 4 0 1 1 8 0 M16 4q6 3 0 7 M17 14q5 1 5 7",
	"M5 2h9l5 5v15H5z M14 2v6h5 M9 12h6 M9 16h6",
	"M8 4H4v18h16V4h-4 M8 2h8v5H8z M8 14l3 3 5-6",
	"M3 12a9 9 0 1 0 2-6L2 9M2 4v5h5 M12 7v6l4 2",
	"M4 22V3h12v19 M16 10h5v12H2 M8 7h4 M8 11h4 M8 15h4",
	"M16 7a4 4 0 1 1-8 0a4 4 0 1 1 8 0 M4 21a8 7 0 0 1 16 0",
	"M4 3h16a2 2 0 0 1 2 2v11a2 2 0 0 1-2 2H8l-6 4V5a2 2 0 0 1 2-2 M8 10h8 M12 6v8",
	"M5 3h14v18H5z M9 8h6 M9 12h6 M9 16h3",
	"M3 7h18l-4-4 M21 17H3l4 4",
	"M3 3v18h18 M7 15l4-5 4 3 5-8",
	"M2 12h5l3-8 4 16 3-8h5",
	"M5 3h14v18H5z M8 8h8 M8 12h8 M8 16h5",
];
function Icon({ n }: { n: number }) {
	return (
		<svg
			width="19"
			height="19"
			viewBox="0 0 24 24"
			fill="none"
			stroke="currentColor"
			strokeWidth="1.7"
			strokeLinecap="round"
			aria-hidden="true"
		>
			<path d={paths[n]} />
		</svg>
	);
}
const date = (s: string) =>
	new Date(s).toLocaleString("en-US", {
		month: "short",
		day: "numeric",
		year: "numeric",
		hour: "numeric",
		minute: "2-digit",
	});
function Badge({ status }: { status: string }) {
	return (
		<span className={`badge ${status}`}>{status.replaceAll("_", " ")}</span>
	);
}
function Documents({ rows }: { rows: Doc[] }) {
	return (
		<div className="scroll">
			<table>
				<thead>
					<tr>
						<th>Document</th>
						<th>Patient</th>
						<th>Status</th>
						<th>Submitted</th>
					</tr>
				</thead>
				<tbody>
					{rows.map((d) => (
						<tr key={d.id}>
							<td>
								<a href={`#document/${d.id}`}>{d.filename}</a>
								<small>
									{d.document_type || "Unclassified"}{" "}
									{d.warnings?.length ? " · Check source" : ""}
								</small>
							</td>
							<td>
								<a href={`#patient/${d.patient_id}`}>{d.patient}</a>
							</td>
							<td>
								<Badge status={d.status} />
							</td>
							<td>{date(d.created_at)}</td>
						</tr>
					))}
				</tbody>
			</table>
			{!rows.length && <p>No matching documents.</p>}
		</div>
	);
}
function Activity({
	rows,
	full = false,
}: {
	rows: EventRow[];
	full?: boolean;
}) {
	return (
		<>
			{rows.map((e) => (
				<div className="event" key={e.created_at + e.action + e.target_id}>
					<span>
						<a href={`#${e.target_type}/${e.target_id}`}>{e.action}</a> ·{" "}
						{e.patient}
						<small>
							{date(e.created_at)}
							{full ? ` · ${e.actor || "Worker"}` : ""}
						</small>
					</span>
				</div>
			))}
			{!rows.length && <p>No events yet.</p>}
		</>
	);
}
function Dashboard({ data }: { data: Summary }) {
	return (
		<>
			<div className="metrics">
				{Object.entries(labels).map(([k, l]) => (
					<section key={k}>
						<small>{l}</small>
						<strong>{data.counts[k]}</strong>
					</section>
				))}
			</div>
			<div className="split">
				<section>
					<h2>Document mix</h2>
					<small>Extracted documents by type</small>
					{data.types.map((t) => (
						<div className="bar" key={t.label}>
							<span>{t.label}</span>
							<meter
								min={0}
								max={Math.max(...data.types.map((x) => x.n))}
								value={t.n}
								aria-label={t.label}
							/>
							<b>{t.n}</b>
						</div>
					))}
					{!data.types.length && <p>No extractions yet.</p>}
				</section>
				<section>
					<h2>Patient activity</h2>
					<Activity rows={data.activity.slice(0, 4)} />
				</section>
			</div>
			<section>
				<div className="line">
					<h2>Recent documents</h2>
					<a href="#Documents">All documents →</a>
				</div>
				<Documents rows={data.recent} />
			</section>
		</>
	);
}
function NewPatient({ save }: { save: (body: object) => void }) {
	return (
		<section>
			<form
				className="split"
				onSubmit={(e) => {
					e.preventDefault();
					save({
						...Object.fromEntries(new FormData(e.currentTarget)),
						synthetic: true,
					});
				}}
			>
				{[
					"first_name",
					"last_name",
					"external_id",
					"birth_date",
					"demographic",
					"contact",
				].map((k, i) => (
					<label key={k}>
						{
							[
								"First name",
								"Last name",
								"MRN · uppercase letters, digits or hyphen",
								"Date of birth",
								"Preferred language",
								"Email · @example.test only",
							][i]
						}
						<input name={k} required={i < 4} type={i === 3 ? "date" : "text"} />
					</label>
				))}
				<label>
					<input type="checkbox" required /> Synthetic information only
				</label>
				<button type="submit">Create patient</button>
			</form>
		</section>
	);
}
function Profile({
	person,
	docs,
	events,
	write,
	upload,
}: {
	person: Patient;
	docs: Doc[];
	events: EventRow[];
	write: boolean;
	upload: (body: FormData) => void;
}) {
	return (
		<>
			<section>
				<div className="line">
					<h2>
						{person.first_name} {person.last_name}
					</h2>
					<b>{person.external_id}</b>
					{write && (
						<>
							<a href={`#Clinical Summaries/${person.id}`}>Summaries</a>
							<a href={`#FHIR Interoperability/${person.id}`}>FHIR resources</a>
						</>
					)}
					{write && (
						<a className="primary" href={`#Assistant/${person.id}`}>
							Ask assistant
						</a>
					)}
				</div>
				<p>
					Born {person.birth_date} · {person.demographic || "Language unknown"}{" "}
					· {person.contact || "No contact"}
				</p>
				<small>
					ID {person.id} · Created {date(person.created_at)} · Updated{" "}
					{date(person.updated_at)}
				</small>
			</section>
			{write && (
				<section>
					<h2>Upload document</h2>
					<form
						className="upload"
						onSubmit={(e) => {
							e.preventDefault();
							upload(new FormData(e.currentTarget));
						}}
					>
						<label>
							TXT or text PDF · 10 MB maximum
							<input type="file" name="file" accept=".pdf,.txt" required />
						</label>
						<label>
							<input name="synthetic" value="true" type="checkbox" required /> I
							confirm this file is synthetic
						</label>
						<button type="submit">Upload</button>
					</form>
				</section>
			)}
			<section>
				<h2>Clinical documents</h2>
				<Documents rows={docs} />
			</section>
			<div className="split">
				<section>
					<h2>Approved record</h2>
					{[
						"encounter",
						"medication",
						"observation",
						"allergy",
						"condition",
						"follow-up",
					].map((kind) => {
						const rows = person.approved.filter((x) => x.field.kind === kind);
						return (
							<div key={kind}>
								<h3>{kind}</h3>
								{!rows.length && <small>None documented</small>}
								{rows.map(({ field: f, document_id: id }) => (
									<a
										className="fact"
										key={id + f.quote}
										href={`#document/${id}`}
									>
										{f.name} · {f.value} {f.unit} {f.effective_date}
									</a>
								))}
							</div>
						);
					})}
				</section>
				<section>
					<h2>Patient timeline</h2>
					<Activity rows={events} />
				</section>
			</div>
		</>
	);
}
function Review({
	doc,
	write,
	save,
}: {
	doc: Doc;
	write: boolean;
	save: (url: string, body: object) => void;
}) {
	const [reason, setReason] = useState("");
	const [changes, setChanges] = useState<Record<number, string>>({});
	const run = doc.run;
	const pending = doc.status === "needs_review" && write;
	const fields = run?.output_json.fields || [];
	function decide(decision: string) {
		save(`reviews/${doc.id}/decision`, {
			decision,
			reason,
			expected_version: doc.version,
			corrected_fields: changes,
		});
	}
	return (
		<>
			<section>
				<div className="line">
					<h2>{doc.filename}</h2>
					<Badge status={doc.status} />
				</div>
				<p>
					<a href={`#patient/${doc.patient_id}`}>{doc.patient}</a> ·{" "}
					{doc.external_id} · {doc.bytes} bytes ·{" "}
					<a href={`/api/v1/documents/${doc.id}/file`} download>
						Download original
					</a>
				</p>
				{doc.jobs.map((j) => (
					<small key={j.attempt}>
						Attempt {j.attempt} · {j.status} · {date(j.created_at)} {j.error}
					</small>
				))}
				{doc.status === "failed" && write && doc.jobs.length < 3 && (
					<button
						type="button"
						onClick={() => save(`documents/${doc.id}/retry`, {})}
					>
						Retry processing
					</button>
				)}
			</section>
			{run && (
				<div className="split review">
					<section>
						<h2>Source text</h2>
						{doc.pages.map((p) => (
							<div key={p.page_number}>
								<h3>Page {p.page_number}</h3>
								<pre>{p.content}</pre>
							</div>
						))}
					</section>
					<section>
						<h2>
							{doc.status === "approved"
								? "Approved fields"
								: "Extraction draft"}
						</h2>
						<small>
							Offline mock · {run.model} · {run.latency_ms} ms
						</small>
						{run.reviewer && (
							<p>
								{doc.status} by {run.reviewer} · {date(run.reviewed_at)}{" "}
								{run.reason}
							</p>
						)}
						{doc.warnings?.map((w) => (
							<p className="warning" key={w}>
								{w}
							</p>
						))}
						{fields.map((f, i) => (
							<div className="field" key={f.quote + f.page}>
								<label>
									{f.name} {f.unit}
									<input
										disabled={!pending}
										value={
											changes[i] ??
											run.corrected_json?.fields[i]?.value ??
											f.value
										}
										onChange={(e) =>
											setChanges({ ...changes, [i]: e.target.value })
										}
									/>
								</label>
								<small>
									Page {f.page} · {f.quote}
								</small>
								{run.corrected_json &&
									run.corrected_json.fields[i].value !== f.value && (
										<small>Original draft: {f.value}</small>
									)}
							</div>
						))}
						{pending && (
							<>
								<label>
									Reason if rejecting
									<input
										maxLength={300}
										value={reason}
										onChange={(e) => setReason(e.target.value)}
									/>
								</label>
								<div className="line">
									<button
										type="button"
										className="secondary"
										disabled={!reason.trim()}
										onClick={() => decide("rejected")}
									>
										Reject
									</button>
									<button
										type="button"
										disabled={!fields.length}
										onClick={() => decide("approved")}
									>
										Approve record
									</button>
								</div>
							</>
						)}
					</section>
				</div>
			)}
		</>
	);
}

export default function Workspace({
	user,
	logout,
	error,
}: {
	user: User;
	logout: (e: FormEvent<HTMLFormElement>) => void;
	error: string;
}) {
	const [route, setRoute] = useState("Overview");
	const [collapsed, collapse] = useState(false);
	const [page, setPage] = useState(1);
	const [query, search] = useState("");
	const [sort, order] = useState("name");
	const [filter, filterBy] = useState("");
	const [notice, notify] = useState("");
	const [failure, fail] = useState("");
	const [busy, setBusy] = useState(false);
	const [revision, refresh] = useState(0);
	const [data, setData] = useState<{
		dashboard?: Summary;
		patients?: Patient[];
		person?: Patient;
		docs?: Doc[];
		events?: EventRow[];
		doc?: Doc;
		total?: number;
	} | null>(null);
	const [view, id] = route.split("/");
	const write = user.role !== "viewer";
	const title =
		view === "patient"
			? "Patient profile"
			: view === "document"
				? "Document review"
				: view;
	useEffect(() => {
		const go = () => {
			setData(null);
			setPage(1);
			search("");
			order("name");
			filterBy("");
			fail("");
			setRoute(decodeURIComponent(location.hash.slice(1)) || "Overview");
			window.scrollTo(0, 0);
		};
		go();
		window.addEventListener("hashchange", go);
		return () => window.removeEventListener("hashchange", go);
	}, []);
	useEffect(() => {
		let active = true;
		let timer: ReturnType<typeof setTimeout>;
		void revision;
		const params = `?page=${page}`;
		async function load() {
			const result: NonNullable<typeof data> = {};
			if (view === "Overview") result.dashboard = await api("metrics/overview");
			if (view === "Patients") {
				const list = await api<List<Patient>>(
					"patients" +
						params +
						"&sort=" +
						sort +
						"&pending=" +
						Boolean(filter) +
						"&q=" +
						encodeURIComponent(query),
				);
				result.patients = list.items;
				result.total = list.total;
			}
			if (view === "Documents" || view === "Review queue") {
				const list = await api<List<Doc>>(
					(view === "Documents" ? "documents" : "reviews") +
						params +
						(filter ? `&status=${filter}` : ""),
				);
				result.docs = list.items;
				result.total = list.total;
			}
			if (view === "Audit logs") {
				const list = await api<List<EventRow>>(`audit-events${params}`);
				result.events = list.items;
				result.total = list.total;
			}
			if (view === "patient") {
				result.person = await api(`patients/${id}`);
				result.docs = (
					await api<List<Doc>>(`documents?limit=100&patient_id=${id}`)
				).items;
				result.events = (
					await api<List<EventRow>>(`patients/${id}/timeline?limit=30`)
				).items;
			}
			if (view === "document") {
				result.doc = await api<Doc>(`documents/${id}`);
				if (active && ["queued", "processing"].includes(result.doc.status))
					timer = setTimeout(() => refresh((n) => n + 1), 1200);
			}
			if (active) {
				setData(result);
				fail("");
			}
		}
		load().catch((e) => {
			if (active) fail(e.message);
		});
		return () => {
			active = false;
			clearTimeout(timer);
		};
	}, [view, id, query, filter, sort, page, revision]);
	async function save(path: string, body: object, target = "") {
		setBusy(true);
		fail("");
		try {
			const result = await api<{ id: string }>(path, body);
			notify(
				target === "document"
					? "Upload received. Processing automatically."
					: "Changes saved",
			);
			setTimeout(() => notify(""), 4000);
			if (target) location.hash = `${target}/${result.id}`;
			else refresh((n) => n + 1);
		} catch (e) {
			fail((e as Error).message);
		} finally {
			setBusy(false);
		}
	}
	const active =
		view === "patient" || view === "New patient"
			? "Patients"
			: view === "document"
				? "Documents"
				: view;
	return (
		<div className={collapsed ? "shell collapsed" : "shell"}>
			<aside>
				<div className="brand">
					<b>✚</b>
					<span>CareFlow AI</span>
				</div>
				<nav>
					{links.map((l, i) =>
						((i === 4 || (i >= 10 && i < 12)) && user.role !== "admin") ||
						(i >= 7 && !write) ? null : (
							<a
								key={l}
								aria-label={l}
								title={l}
								aria-current={active === l ? "page" : undefined}
								href={`#${l}`}
							>
								<Icon n={i} />
								<span>{l}</span>
							</a>
						),
					)}
				</nav>
				<div className="account">
					<details>
						<summary aria-label="Account menu">
							<b>{user.email[0].toUpperCase()}</b>
							<span>
								{user.email}
								<small>{user.role}</small>
							</span>
						</summary>
						<a href="#Profile">My profile</a>
						<a href="#Organization settings">Organization</a>
					</details>
				</div>
			</aside>
			<div className="content">
				<header>
					<button
						className="toggle"
						type="button"
						aria-label="Toggle sidebar"
						onClick={() => collapse(!collapsed)}
					>
						☰
					</button>
					<span>
						<a href="#Overview">{user.name} workspace</a> / {title}
					</span>
					<strong>Synthetic data only · Informational use</strong>
					<form onSubmit={logout}>
						<button className="secondary" type="submit">
							Sign out
						</button>
					</form>
				</header>
				<main>
					<div className="line">
						<div>
							<small className="eyebrow">{user.name} workspace</small>
							<h1>{title}</h1>
						</div>
						{view === "Overview" && (
							<a className="primary" href="#Review queue">
								Open review queue →
							</a>
						)}
						{view === "Patients" && write && (
							<a className="primary" href="#New patient">
								+ New patient
							</a>
						)}
						{view === "Documents" && write && (
							<a className="primary" href="#Patients">
								Select patient to upload
							</a>
						)}
					</div>
					{(failure || error) && <div role="alert">{failure || error}</div>}
					{(notice || busy) && (
						<div role="status">{busy ? "Saving…" : notice}</div>
					)}
					{!data && !failure && <p>Loading workspace…</p>}
					<fieldset disabled={busy}>
						{data?.dashboard && <Dashboard data={data.dashboard} />}
						{data?.patients && (
							<section>
								<div className="line">
									<input
										type="search"
										aria-label="Search patients"
										placeholder="Search name or MRN"
										value={query}
										onChange={(e) => {
											search(e.target.value);
											setPage(1);
										}}
									/>
									<select
										aria-label="Sort patients"
										value={sort}
										onChange={(e) => {
											order(e.target.value);
											setPage(1);
										}}
									>
										<option value="name">Last name</option>
										<option value="newest">Newest</option>
										<option value="oldest">Oldest</option>
									</select>
									<label>
										<input
											type="checkbox"
											checked={!!filter}
											onChange={(e) => {
												filterBy(e.target.checked ? "pending" : "");
												setPage(1);
											}}
										/>{" "}
										Needs review
									</label>
								</div>
								<div className="scroll">
									<table>
										<thead>
											<tr>
												<th>Patient</th>
												<th>MRN</th>
												<th>Date of birth</th>
												<th>Created</th>
											</tr>
										</thead>
										<tbody>
											{data.patients.map((p) => (
												<tr key={p.id}>
													<td>
														<a href={`#patient/${p.id}`}>
															{p.first_name} {p.last_name}
														</a>
													</td>
													<td>{p.external_id}</td>
													<td>{p.birth_date}</td>
													<td>{date(p.created_at)}</td>
												</tr>
											))}
										</tbody>
									</table>
									{!data.total && <p>No matching patients.</p>}
								</div>
							</section>
						)}
						{view === "New patient" && write && (
							<NewPatient save={(body) => save("patients", body, "patient")} />
						)}
						{data?.person && (
							<Profile
								person={data.person}
								docs={data.docs || []}
								events={data.events || []}
								write={write}
								upload={(body) =>
									save(`patients/${id}/documents`, body, "document")
								}
							/>
						)}
						{data?.docs && !data.person && (
							<section>
								<select
									aria-label="Status"
									value={filter}
									onChange={(e) => {
										filterBy(e.target.value);
										setPage(1);
									}}
								>
									{(view === "Documents"
										? [
												"",
												"queued",
												"processing",
												"needs_review",
												"failed",
												"approved",
												"rejected",
											]
										: ["", "approved", "rejected"]
									).map((v) => (
										<option key={v} value={v}>
											{v.replaceAll("_", " ") ||
												(view === "Documents"
													? "All statuses"
													: "Pending review")}
										</option>
									))}
								</select>
								<Documents rows={data.docs} />
							</section>
						)}
						{data?.doc && (
							<Review
								key={data.doc.id + data.doc.status}
								doc={data.doc}
								write={write}
								save={save}
							/>
						)}
						{data?.events && !data.person && (
							<section>
								<Activity rows={data.events} full />
							</section>
						)}
						{data?.total !== undefined && (
							<div className="line">
								<button
									className="secondary"
									type="button"
									disabled={page === 1}
									onClick={() => setPage(page - 1)}
								>
									Previous
								</button>
								<small>
									Page {page} · {data.total} records
								</small>
								<button
									className="secondary"
									type="button"
									disabled={page * 10 >= data.total}
									onClick={() => setPage(page + 1)}
								>
									Next
								</button>
							</div>
						)}
						{view === "Organization settings" && (
							<section>
								<h2>{user.name} workspace</h2>
								<p>Organization ID · {user.tenant_id}</p>
								<p>Storage · Private local files</p>
								<p>Extraction · Offline mock with required human review</p>
								<small>Read-only configuration</small>
							</section>
						)}
						{(view === "FHIR Interoperability" ||
							view === "Clinical Summaries") &&
							write && <Clinical key={route} view={view} id={id} />}
						{view === "AI Evaluations" && user.role === "admin" && (
							<Evaluations />
						)}
						{view === "AI Operations" && user.role === "admin" && (
							<Operations />
						)}
						{view === "Assistant" && write && (
							<Assistant key={id} initial={id} admin={user.role === "admin"} />
						)}
						{view === "Financial Intelligence" && write && (
							<Financial initial={id} />
						)}
						{view === "Profile" && (
							<section>
								<h2>{user.email}</h2>
								<p>Role · {user.role}</p>
								<p>Workspace · {user.name}</p>
								<p>Session duration · 1 hour</p>
							</section>
						)}
					</fieldset>
				</main>
			</div>
		</div>
	);
}
