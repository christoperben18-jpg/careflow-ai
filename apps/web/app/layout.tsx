import "./style.css";

export const metadata = { title: "CareFlow AI | Workspace" };
export default function Layout({ children }: { children: React.ReactNode }) {
	return (
		<html lang="en">
			<body>{children}</body>
		</html>
	);
}
