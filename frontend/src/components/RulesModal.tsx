import { X } from "lucide-react";

interface Props {
  open: boolean;
  onClose: () => void;
}

export function RulesModal({ open, onClose }: Props) {
  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 p-4 backdrop-blur-sm">
      <div className="w-full max-w-2xl rounded-2xl border border-slate-700 bg-[#0b1c26] p-5 shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-800 pb-3">
          <div>
            <h2 className="text-base font-bold text-slate-100">
              Spotter Risk, Load &amp; Recommendation Rules
            </h2>
            <p className="text-xs text-slate-400">
              Applied at every checkpoint using the truck&apos;s estimated arrival time
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-slate-100"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="mt-4 space-y-4 text-xs">
          <div>
            <h3 className="mb-2 font-semibold uppercase tracking-wider text-cyan-300">
              Weather Thresholds
            </h3>
            <div className="overflow-x-auto rounded-lg border border-slate-800">
              <table className="w-full text-left">
                <thead className="bg-slate-900/90 text-slate-300">
                  <tr>
                    <th className="px-3 py-2">Condition</th>
                    <th className="px-3 py-2 text-emerald-300">Low</th>
                    <th className="px-3 py-2 text-amber-300">Moderate</th>
                    <th className="px-3 py-2 text-orange-300">High</th>
                    <th className="px-3 py-2 text-red-300">Severe</th>
                    <th className="px-3 py-2 text-rose-300">No Travel</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/80 text-slate-200">
                  <tr>
                    <td className="px-3 py-2 font-semibold">Wind</td>
                    <td className="px-3 py-2">&lt;25 mph</td>
                    <td className="px-3 py-2">25–34</td>
                    <td className="px-3 py-2">35–44</td>
                    <td className="px-3 py-2">45–54</td>
                    <td className="px-3 py-2">&ge;55 mph</td>
                  </tr>
                  <tr>
                    <td className="px-3 py-2 font-semibold">Rain</td>
                    <td className="px-3 py-2">&lt;0.10 in/hr</td>
                    <td className="px-3 py-2">0.10–0.25</td>
                    <td className="px-3 py-2">0.25–0.50</td>
                    <td className="px-3 py-2">0.50–1.00</td>
                    <td className="px-3 py-2">&gt;1.00</td>
                  </tr>
                  <tr>
                    <td className="px-3 py-2 font-semibold">Snow</td>
                    <td className="px-3 py-2">&lt;0.5 in/hr</td>
                    <td className="px-3 py-2">0.5–1.0</td>
                    <td className="px-3 py-2">1.0–2.0</td>
                    <td className="px-3 py-2">2.0–3.0</td>
                    <td className="px-3 py-2">&gt;3.0</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="rounded-lg border border-slate-800 bg-slate-900/50 p-3">
              <h3 className="mb-1.5 font-semibold uppercase tracking-wider text-amber-300">
                Load Weight Rules
              </h3>
              <ul className="space-y-1 text-slate-300">
                <li>&bull; &ge;55 mph wind &rarr; <strong>No Travel</strong> for any load</li>
                <li>&bull; 45–54 mph + &gt;30,000 lb &rarr; <strong>No Travel</strong></li>
                <li>&bull; 35–44 mph + &gt;40,000 lb &rarr; <strong>Severe</strong></li>
              </ul>
            </div>

            <div className="rounded-lg border border-slate-800 bg-slate-900/50 p-3">
              <h3 className="mb-1.5 font-semibold uppercase tracking-wider text-emerald-300">
                Route Recommendation Order
              </h3>
              <ol className="list-inside list-decimal space-y-1 text-slate-300">
                <li>Avoid No Travel &amp; fewest Severe miles</li>
                <li>Fewest High miles</li>
                <li>Lowest average risk</li>
                <li>Shortest travel time</li>
              </ol>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
