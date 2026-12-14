"use client";
import Workspace from "./workspace";
import { useEffect, useState } from "react";

type Identity = {
	tenant_id: string;
	email: string;
	name: string;
	role: string;
};

async function identity(): Promise<Identity | null> {
	const result = await fetch("/api/v1/me", { cache: "no-store" });
	if (result.status === 401) return null;
	if (!result.ok) throw Error();
	return result.json();
}

export default function Home() {
	const [user, setUser] = useState<Identity | null>(null);
	const [busy, setBusy] = useState(true);
	const [error, setError] = useState("");

	useEffect(() => {
		let active = true;
		identity()
			.then((value) => {
				if (active) setUser(value);
			})
			.catch(() => {
				if (active) setError("Could not check your session. Reload to retry.");
			})
			.finally(() => {
				if (active) setBusy(false);
			});
		return () => {
			active = false;
		};
	}, []);

	async function submit(event: React.FormEvent<HTMLFormElement>) {
		event.preventDefault();
		setBusy(true);
		setError("");
		try {
			const response = await fetch(`/api/v1/${user ? "logout" : "login"}`, {
				method: "POST",
				headers: { "Content-Type": "application/json", "X-CareFlow": "1" },
				body: user
					? undefined
					: JSON.stringify(
							Object.fromEntries(new FormData(event.currentTarget)),
						),
			});
			if (response.status === 401)
				return setError("Check your email and password.");
			if (!response.ok) throw Error();
			const next = await identity();
			if (!user && !next)
				setError("Allow secure cookies and use localhost to sign in.");
			if (!next) history.replaceState(null, "", location.pathname);
			setUser(next);
		} catch {
			setError("Could not verify your session. Reload and try again.");
		} finally {
			setBusy(false);
		}
	}

	if (user) return <Workspace user={user} logout={submit} error={error} />;
	return (
		<main className="login">
			<strong>? CareFlow AI</strong>
			<p>Synthetic data only ? Offline demo</p>
			<form className="space-y-6" onSubmit={submit} aria-busy={busy}>
				<h1>Sign in</h1>
				<label>
					Email address
					<input name="email" type="email" autoComplete="username" required />
				</label>
				<label>
					Password
					<input
						name="password"
						type="password"
						autoComplete="current-password"
						required
					/>
				</label>
				{error && <p role="alert">{error}</p>}
				<button type="submit" disabled={busy}>
					{busy ? "Checking session?" : "Sign in"}
				</button>
			</form>
		</main>
	);
}
