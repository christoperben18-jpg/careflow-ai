export async function api<T>(path: string, body?: object): Promise<T> {
	const response = await fetch(`/api/v1/${path}`, {
		cache: "no-store",
		method: body ? "POST" : "GET",
		headers: {
			"X-CareFlow": "1",
			...(body instanceof FormData
				? {}
				: { "Content-Type": "application/json" }),
		},
		body: body instanceof FormData ? body : JSON.stringify(body),
	});
	if (response.status === 401) location.reload();
	if (!response.ok)
		throw Error(
			(await response.json().catch(() => ({}))).message ||
				"Request failed. Try again.",
		);
	return response.json();
}
