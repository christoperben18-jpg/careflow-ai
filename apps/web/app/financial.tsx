"use client";
import { useEffect, useState } from "react";
import { api } from "./api";

type Person = { id: string; first_name: string; last_name: string; external_id: string };
type Document = { id: string; filename: string; status: string };
type Values = Record<"allowed" | "deductible" | "met" | "coinsurance" | "oop", string>;
type Detail = {
	document: string;
	document_id: string;
	status: string;
	version: number;
	values: Values;
	citations: Record<keyof Values, { page: number; quote: string }>;
	estimate: {
		applied_deductible: string;
		coinsurance_before_cap: string;
		patient: string;
		insurer: string;
	} | null;
	reviewer_id: string | null;
	reviewer: string | null;
	assumptions: string;
};
const labels: Record<keyof Values, string> = {
	allowed: "Allowed treatment cost ($)",
	deductible: "Annual deductible ($)",
	met: "Deductible already met ($)",
	coinsurance: "Coinsurance (%)",
	oop: "Remaining out-of-pocket maximum ($)",
};
const money = (v: string) =>
	Number(v).toLocaleString("en-US", { style: "currency", currency: "USD" });

export default function Financial({ initial }: { initial?: string }) {
	const [people, setPeople] = useState<Person[]>([]);
	const [person, selectPerson] = useState(initial || "");
	const [documents, setDocuments] = useState<Document[]>([]);
	const [document, selectDocument] = useState("");
	const [detail, setDetail] = useState<Detail | null>(null);
	const [values, setValues] = useState<Values | null>(null);
	const [message, setMessage] = useState("");
	const [busy, setBusy] = useState(false);
	useEffect(() => {
		api<{ items: Person[] }>("patients?limit=100")
			.then((r) => {
				setPeople(r.items);
			})
			.catch((e) => setMessage(e.message));
	}, []);
	useEffect(() => {
		if (!person) return;
		setDetail(null);
		api<{ items: Document[] }>(`documents?patient_id=${person}&limit=100`)
			.then((r) => {
				setDocuments(r.items);
				selectDocument(r.items[0]?.id || "");
			})
			.catch((e) => setMessage(e.message));
	}, [person]);
	async function load(target = document) {
		if (!person || !target) return;
		setBusy(true);
		setMessage("");
		try {
			const data = await api<Detail>(`patients/${person}/benefits/${target}`);
			const list = await api<{ items: Document[] }>(`documents?patient_id=${person}&limit=100`);
			setDocuments(list.items);
			setDetail(data);
			setValues(data.values);
		} catch (e) {
			setDetail(null);
			setMessage((e as Error).message);
		} finally {
			setBusy(false);
		}
	}
	async function upload(file: File) {
		if (!person) return;
		const form = new FormData();
		form.append("file", file);
		form.append("synthetic", "true");
		setBusy(true);
		setMessage("");
		try {
			const result = await api<{ id: string }>(`patients/${person}/documents`, form);
			const list = await api<{ items: Document[] }>(`documents?patient_id=${person}&limit=100`);
			setDocuments(list.items);
			selectDocument(result.id);
			setDetail(null);
			setMessage("Uploaded. Wait for background processing, then select Load benefits.");
		} catch (e) {
			setMessage((e as Error).message);
		} finally {
			setBusy(false);
		}
	}
	async function review() {
		if (!values || !detail || !person) return;
		setBusy(true);
		setMessage("");
		try {
			await api(`patients/${person}/benefits/${document}/review`, {
				expected_version: detail.version,
				values,
			});
			await load();
			setMessage("Benefits reviewed. The illustrative estimate uses the verified values.");
		} catch (e) {
			setMessage((e as Error).message);
			setBusy(false);
		}
	}
	return (
		<>
			<section>
				<h2>Insurance benefits statement</h2>
				<p>Upload a synthetic text or text-based PDF statement. A reviewer must confirm the extracted values before an estimate appears.</p>
				<div className="line">
					<label>Patient
						<select value={person} onChange={(e) => selectPerson(e.target.value)}>
							<option value="">Choose patient</option>
							{people.map((p) => <option key={p.id} value={p.id}>{p.first_name} {p.last_name} · {p.external_id}</option>)}
						</select>
					</label>
					<label>Synthetic benefits document
						<input type="file" accept=".txt,.pdf,text/plain,application/pdf" disabled={!person || busy}
							onChange={(e) => { const file = e.target.files?.[0]; if (file) void upload(file); }} />
					</label>
				</div>
				<div className="line">
					<label>Uploaded document
						<select value={document} onChange={(e) => { selectDocument(e.target.value); setDetail(null); }}>
							{documents.map((d) => <option key={d.id} value={d.id}>{d.filename}</option>)}
						</select>
					</label>
					<button type="button" onClick={() => void load()} disabled={!document || busy}>Load benefits</button>
				</div>
				{message && <p role="status">{message}</p>}
			</section>
			{detail && values && (
				<section>
					<h2>Extracted insurance information · {detail.status}</h2>
					<p><a href={`#document/${document}`}>Inspect {detail.document} and its source pages</a></p>
					<div className="benefitFields">
						{(Object.keys(labels) as (keyof Values)[]).map((key) => (
							<label key={key}>{labels[key]}
								<input type="number" min="0" max={key === "coinsurance" ? "100" : "10000000"} step="0.01"
									value={values[key]} onChange={(e) => setValues({ ...values, [key]: e.target.value })} />
								<small className="benefitSource">Page {detail.citations[key].page} · {detail.citations[key].quote}</small>
							</label>
						))}
					</div>
					<button type="button" onClick={() => void review()} disabled={busy}>Confirm reviewed values</button>
					{detail.reviewer && <small>Reviewed by {detail.reviewer}</small>}
					{detail.estimate && (
						<div className="benefitEstimate">
							<h2>Estimated patient responsibility · {money(detail.estimate.patient)}</h2>
							<p>Applied deductible · {money(detail.estimate.applied_deductible)}</p>
							<p>Coinsurance before out-of-pocket cap · {money(detail.estimate.coinsurance_before_cap)}</p>
							<p>Estimated insurer responsibility · {money(detail.estimate.insurer)}</p>
						</div>
					)}
					<p><small>{detail.assumptions} This estimate is an illustrative calculation, not a coverage or payment quote.</small></p>
				</section>
			)}
		</>
	);
}
