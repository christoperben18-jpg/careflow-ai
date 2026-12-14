"use client";
import { useState, useEffect, useRef } from "react";
import { api } from "./api";

type Patient = {
	id: string;
	external_id: string;
	first_name: string;
	last_name: string;
};
type Thread = { id: string; title: string | null; created_at: string };
type Info = {
	items: Thread[];
	mode: string;
	model: string;
	index: { total: number; ready: number; failed: number };
};
type Citation = {
	chunk_id: string;
	document_id: string;
	filename: string;
	page: number;
	quote: string;
	offset: number;
};
type Answer = {
	conversation_id: string;
	request_id: string;
	answer: string;
	status: string;
	mode: string;
	model: string;
	duration_ms: number;
	citations: Citation[];
	warnings: string[];
};
type Turn = { question: string; response: Answer };
type Preview = {
	document_id: string;
	content: string;
	start: number;
	page: number;
	filename: string;
};
type Operation = {
	id: string;
	retrieved: number;
	metrics: {
		status: string;
		mode: string;
		citations: number;
		duration_ms: number;
	};
};
const suggestions = [
	"What hemoglobin values are documented and on which dates?",
	"What medications are documented for this patient?",
	"What are the latest documented laboratory results?",
	"What allergies are recorded?",
	"Summarize the latest encounter.",
	"What follow-up information is documented?",
	"Which documents support this answer?",
	"What is the patient's blood type?",
];
const label = (p: Patient) =>
	`${p.first_name} ${p.last_name} · ${p.external_id}`;
export default function Assistant({
	initial,
	admin,
}: {
	initial?: string;
	admin: boolean;
}) {
	const [patients, setPatients] = useState<Patient[]>([]);
	const [error, fail] = useState("");
	useEffect(() => {
		let active = true;
		async function load() {
			const list: Patient[] = [];
			for (let page = 1; ; page++) {
				const data = await api<{ items: Patient[]; total: number }>(
					`patients?limit=100&page=${page}`,
				);
				list.push(...data.items);
				if (list.length >= data.total || !data.items.length || !active) break;
			}
			if (active) setPatients(list);
		}
		load().catch((e) => fail(e.message));
		return () => {
			active = false;
		};
	}, []);
	const selected = patients.find((p) => p.id === initial);
	return (
		<div className="assistant">
			<section className="line context">
				<label>
					Patient context
					<select
						value={selected?.id || ""}
						onChange={(e) => {
							location.hash = `Assistant/${e.target.value}`;
						}}
					>
						<option value="">Select a patient</option>
						{patients.map((p) => (
							<option key={p.id} value={p.id}>
								{label(p)}
							</option>
						))}
					</select>
				</label>
				{selected && (
					<a href={`#patient/${selected.id}`}>View patient record →</a>
				)}
				<small>
					Approved documents only · No diagnosis or treatment advice
				</small>
			</section>
			{error && <p role="alert">{error}</p>}
			{selected ? (
				<Room key={selected.id} patient={selected} admin={admin} />
			) : (
				<section>
					<h2>Choose a patient to begin</h2>
					<p>Conversations stay separate for each patient and account.</p>
				</section>
			)}
		</div>
	);
}
function Room({ patient, admin }: { patient: Patient; admin: boolean }) {
	const [info, setInfo] = useState<Info>();
	const [thread, choose] = useState("");
	const [turns, setTurns] = useState<Turn[]>([]);
	const [busy, setBusy] = useState(false);
	const [error, fail] = useState("");
	const [value, setValue] = useState("");
	const [preview, open] = useState<{ ref: Citation; source: Preview }>();
	const [ops, metrics] = useState<Operation[]>();
	const dialog = useRef<HTMLDialogElement>(null);
	const end = useRef<HTMLDivElement>(null);
	const path = "assistant/conversations";
	const list = `${path}?patient_id=${patient.id}`;
	useEffect(() => {
		let active = true;
		let timer: ReturnType<typeof setTimeout>;
		async function load() {
			const data = await api<Info>(list);
			if (active) {
				setInfo(data);
				if (data.index.total > data.index.ready + data.index.failed)
					timer = setTimeout(() => load().catch((e) => fail(e.message)), 1500);
			}
		}
		load().catch((e) => fail(e.message));
		return () => {
			active = false;
			clearTimeout(timer);
		};
	}, [list]);
	async function perform(action: () => Promise<void>) {
		setBusy(true);
		fail("");
		try {
			await action();
		} catch (e) {
			fail((e as Error).message);
		} finally {
			setBusy(false);
		}
	}
	function select(id: string) {
		perform(async () => {
			const data = await api<{ patient_id: string; items: Turn[] }>(
				`${path}/${id}`,
			);
			if (data.patient_id !== patient.id)
				throw Error("Patient context changed");
			choose(id);
			setTurns(data.items);
			setValue("");
		});
	}
	function ask(question: string) {
		if (!question.trim() || busy) return;
		setValue(question);
		perform(async () => {
			const response = await api<Answer>("assistant/query", {
				question,
				conversation_id: thread || null,
				patient_id: patient.id,
			});
			choose(response.conversation_id);
			setTurns((old) => [...old, { question, response }].slice(-20));
			setValue("");
			setInfo(await api<Info>(list));
			end.current?.scrollIntoView({ block: "nearest" });
		});
	}
	function inspect(ref: Citation) {
		perform(async () => {
			const source = await api<Preview>(
				`assistant/evidence/${ref.chunk_id}?patient_id=${patient.id}`,
			);
			if (
				source.document_id !== ref.document_id ||
				source.page !== ref.page ||
				!source.content.includes(ref.quote)
			)
				throw Error("Source changed. Ask again.");
			open({ ref, source });
			dialog.current?.showModal();
		});
	}
	const start = preview
		? Array.from(preview.source.content)
				.slice(0, preview.ref.offset - preview.source.start)
				.join("").length
		: 0;
	return (
		<>
			{error && <p role="alert">{error}</p>}
			<div className="ragGrid">
				<section className="threads">
					<button
						type="button"
						disabled={busy}
						onClick={() =>
							perform(async () => {
								const data = await api<{ id: string }>(path, {
									patient_id: patient.id,
								});
								choose(data.id);
								setTurns([]);
								setValue("");
								setInfo(await api<Info>(list));
							})
						}
					>
						＋ New conversation
					</button>
					<h3>Conversations</h3>
					{info?.items.map((item) => (
						<button
							type="button"
							disabled={busy}
							aria-pressed={thread === item.id}
							className="thread"
							key={item.id}
							onClick={() => select(item.id)}
						>
							{item.title || "New conversation"}
							<small>{new Date(item.created_at).toLocaleString()}</small>
						</button>
					))}
					{!info?.items.length && <small>No saved messages</small>}
					{thread && (
						<button
							type="button"
							className="secondary"
							disabled={busy}
							onClick={() =>
								perform(async () => {
									await api(`${path}/${thread}/archive`, {});
									choose("");
									setTurns([]);
									setValue("");
									setInfo(await api<Info>(list));
								})
							}
						>
							Archive conversation
						</button>
					)}
				</section>
				<section className="chat">
					<div className="line">
						<h2>
							{patient.first_name} {patient.last_name}
						</h2>
						{info && (
							<span className="badge approved">
								{info.mode} · {info.model}
							</span>
						)}
					</div>
					{info && (
						<small>
							{info.index.ready} of {info.index.total} approved documents
							indexed · {info.index.failed} failed
						</small>
					)}
					{!turns.length && (
						<div className="intro">
							<h2>What would you like to check?</h2>
							<p>
								Ask about a documented field. Open a citation to verify the
								original wording.
							</p>
						</div>
					)}
					<div className="messages">
						{turns.map(({ question, response: r }) => (
							<article key={r.request_id}>
								<p className="question">{question}</p>
								<small>
									{r.status.replaceAll("_", " ")} · {r.mode} · {r.duration_ms}{" "}
									ms
								</small>
								{r.warnings.map((w) => (
									<p key={w} className="warning">
										{w}
									</p>
								))}
								<p className="answer">{r.answer}</p>
								<details>
									<summary>Execution details</summary>
									<small>
										Request {r.request_id} / {r.model} / {r.citations.length}{" "}
										citations / {r.duration_ms} ms
									</small>
								</details>
								{r.citations.map((ref, i) => (
									<button
										type="button"
										key={ref.chunk_id + ref.offset}
										className="citation"
										onClick={() => inspect(ref)}
									>
										[{i + 1}] {ref.filename} · Page {ref.page}
									</button>
								))}
								{r.status === "processing_failure" && (
									<button
										type="button"
										className="secondary"
										onClick={() => ask(question)}
									>
										Retry
									</button>
								)}
							</article>
						))}
						<div ref={end} />
					</div>
					{busy && <p role="status">Checking approved evidence…</p>}
					<details open={!turns.length}>
						<summary>Suggested questions</summary>
						{suggestions.map((q) => (
							<button
								type="button"
								className="suggestion"
								disabled={busy}
								key={q}
								onClick={() => ask(q)}
							>
								{q}
							</button>
						))}
					</details>
					<form
						onSubmit={(e) => {
							e.preventDefault();
							ask(value);
						}}
					>
						<input
							maxLength={400}
							required
							aria-label="Question"
							placeholder="Ask about this patient’s record…"
							value={value}
							onChange={(e) => setValue(e.target.value)}
						/>
						<button type="submit" disabled={!value.trim() || busy}>
							Ask
						</button>
					</form>
					<small>
						Synthetic records · Informational use only. Verify sources before
						relying on an answer.
					</small>
				</section>
			</div>
			<dialog ref={dialog} aria-label="Source preview">
				<div className="line">
					<h2>Source preview</h2>
					<button
						type="button"
						className="secondary"
						onClick={() => dialog.current?.close()}
					>
						Close
					</button>
				</div>
				{preview && (
					<>
						<p>
							{preview.source.filename} · Page {preview.source.page}
						</p>
						<pre>
							{preview.source.content.slice(0, start)}
							<mark>{preview.ref.quote}</mark>
							{preview.source.content.slice(start + preview.ref.quote.length)}
						</pre>
						<a href={`#document/${preview.source.document_id}`}>
							Inspect full document →
						</a>
					</>
				)}
			</dialog>
			{admin && (
				<section>
					<button
						type="button"
						className="secondary"
						onClick={() =>
							perform(async () => metrics(await api("assistant/operations")))
						}
					>
						Recent AI operations
					</button>
					{ops && (
						<div className="scroll">
							<table>
								<thead>
									<tr>
										<th>Request</th>
										<th>Mode</th>
										<th>Status</th>
										<th>Chunks</th>
										<th>Citations</th>
										<th>Latency</th>
									</tr>
								</thead>
								<tbody>
									{ops.map((o) => (
										<tr key={o.id}>
											<td>{o.id.slice(0, 8)}</td>
											<td>{o.metrics.mode}</td>
											<td>{o.metrics.status}</td>
											<td>{o.retrieved}</td>
											<td>{o.metrics.citations}</td>
											<td>{o.metrics.duration_ms} ms</td>
										</tr>
									))}
								</tbody>
							</table>
						</div>
					)}
				</section>
			)}
		</>
	);
}
