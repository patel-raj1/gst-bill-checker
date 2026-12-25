import { Link } from "react-router";

import { UploadBox } from "../components/UploadBox";

const CHECKS = [
  ["GST number", "The layout, the state code and the check digit, which catches a misread or mistyped character."],
  ["Kind of tax", "CGST and SGST inside one state, IGST between two states."],
  ["Tax rate", "Compared with the rates on the bill's own date. They changed on 22 September 2025."],
  ["Sums", "Every item, the tax and the total are worked out again, to within one rupee."],
  ["Paid twice", "The same bill from the same supplier is caught, even when its number is typed differently."],
];

export function Home() {
  return (
    <>
      <div className="mx-auto grid max-w-[84rem] gap-10 px-4 pt-10 pb-14 sm:px-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)] lg:items-center lg:gap-16 lg:pt-14">
        <div>
          <h1 className="text-[clamp(2.5rem,5.6vw,4.5rem)] leading-[1.02] font-bold tracking-[-0.015em] text-carbon narrow">Check a purchase bill before you pay it</h1>
          <p className="mt-6 max-w-[52ch] text-xl leading-relaxed">
            One wrong digit in a GST number or a tax amount can hold up your tax credit. This tool reads the bill, checks it against the GST rules and shows you what to fix. You decide what gets approved.
          </p>
          <div className="mt-8 flex flex-wrap items-center gap-x-5 gap-y-3">
            <Link to="/bills" className="btn btn-main min-h-13 px-6 text-lg">
              Try the sample bills
            </Link>
            <p className="text-soft">No sign-up. All sample businesses are invented.</p>
          </div>
        </div>
        <MarkedBill />
      </div>

      <div className="border-y border-rule bg-white">
        <div className="mx-auto grid max-w-[84rem] gap-x-16 gap-y-6 px-4 py-12 sm:px-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
          <div>
            <h2 className="text-3xl font-bold text-carbon narrow">What gets checked</h2>
            <p className="mt-3 max-w-[48ch]">The AI only copies what is printed. Every check below is ordinary code with tests, so the same bill always gets the same answer.</p>
          </div>
          <dl className="divide-y divide-rule">
            {CHECKS.map(([name, text]) => (
              <div key={name} className="grid gap-x-6 py-3 first:pt-0 last:pb-0 sm:grid-cols-[9rem_1fr]">
                <dt className="font-bold">{name}</dt>
                <dd className="max-w-[60ch]">{text}</dd>
              </div>
            ))}
          </dl>
        </div>
      </div>

      <div className="mx-auto max-w-[84rem] px-4 py-12 sm:px-8">
        <UploadBox />
        <p className="mt-6 max-w-[70ch] text-soft">Your copy of the demo is private to this browser. It stops working after 24 hours and is then deleted. To limit uploads, a scrambled form of your network address is kept for the day. This is a demo, not tax advice.</p>
      </div>
    </>
  );
}

/** A real sample bill with the mistake this tool finds in it. */
function MarkedBill() {
  return (
    <figure className="relative mx-auto w-full max-w-[40rem]">
      <div className="absolute inset-0 translate-x-3 translate-y-3 bg-pink-copy sm:translate-x-5 sm:translate-y-5" />
      <div className="absolute inset-0 translate-x-1.5 translate-y-1.5 bg-yellow-copy sm:translate-x-2.5 sm:translate-y-2.5" />
      <div className="relative overflow-hidden bg-white">
        <svg viewBox="0 0 1240 960" role="img" aria-label="A sample bill from Sample Hardware Mart. The total, Rs 9,064.00, is circled in red." className="block w-full">
          <image href="/sample-bill.png" width="1240" height="1500" />
          <path className="pencil-ring" pathLength={1} d="M 1185 742 C 1160 690, 760 680, 735 742 C 720 800, 1130 812, 1192 760 C 1205 735, 1150 705, 1060 700" fill="none" stroke="#b81f2d" strokeWidth="7" strokeLinecap="round" />
        </svg>
        <figcaption className="pencil-note absolute bottom-[3.5%] left-[4%] max-w-[54%] text-[clamp(0.9375rem,2.6vw,1.375rem)] leading-tight font-bold text-pencil">
          Total should be 8,614.00, the bill says 9,064.00
        </figcaption>
      </div>
    </figure>
  );
}
