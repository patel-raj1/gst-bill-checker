import { Link } from "react-router";

export function NotFound({ title = "There is no page here", text = "The address may be mistyped." }: { title?: string; text?: string }) {
  return (
    <div className="mx-auto max-w-[84rem] px-4 py-16 sm:px-8">
      <h1 className="text-4xl font-bold text-carbon narrow">{title}</h1>
      <p className="mt-3 mb-6 max-w-[60ch]">{text}</p>
      <Link to="/bills" className="btn">
        See all bills
      </Link>
    </div>
  );
}
