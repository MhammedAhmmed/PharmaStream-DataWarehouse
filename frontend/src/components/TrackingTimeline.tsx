// import {
//   Factory,
//   Warehouse,
//   Store,
//   Users,
//   CheckCircle2,
//   Clock,
//   ChevronRight,
// } from "lucide-react";
// import type { MedicinePathData } from "../data/requester";

// interface Props {
//   data: MedicinePathData;
// }

// interface Step {
//   icon: React.ReactNode;
//   title: string;
//   subtitle?: string;
//   date?: string;
//   status: "completed" | "pending";
//   detail?: string;
// }

// function formatDate(dateStr: string): string {
//   return new Date(dateStr).toLocaleDateString("en-GB", {
//     day: "2-digit",
//     month: "long",
//     year: "numeric",
//   });
// }

// export default function TrackingTimeline({ data }: Props) {
//   const steps: Step[] = [
//     {
//       icon: <Factory className="w-5 h-5" />,
//       title: "Manufacturing",
//       subtitle: data.creation_factory,
//       date: formatDate(data.production_date),
//       status: "completed",
//       detail: data.factory_location,
//     },
//     {
//       icon: <Warehouse className="w-5 h-5" />,
//       title: "Central Stock",
//       subtitle: data.stock_shipped_to ?? "Not yet dispatched",
//       date: data.shipped_to_stock_date ? formatDate(data.shipped_to_stock_date) : undefined,
//       status: data.stock_shipped_to ? "completed" : "pending",
//     },
//     {
//       icon: <Store className="w-5 h-5" />,
//       title: "Pharmacy",
//       subtitle: data.pharmacy_shipped_to ?? "Not yet dispatched",
//       date: data.shipped_to_pharmacy_date ? formatDate(data.shipped_to_pharmacy_date) : undefined,
//       status: data.pharmacy_shipped_to ? "completed" : "pending",
//     },
//     {
//       icon: <Users className="w-5 h-5" />,
//       title: "Patients",
//       subtitle:
//         data.packs_sold_to && data.packs_sold_to.length > 0
//           ? `${data.packs_sold_to.length} pack(s) distributed`
//           : "No packs sold yet",
//       status: data.packs_sold_to && data.packs_sold_to.length > 0 ? "completed" : "pending",
//     },
//   ];

//   const completedCount = steps.filter((s) => s.status === "completed").length;
//   const progressPct = (completedCount / steps.length) * 100;

//   return (
//     <div className="space-y-8">
//       {/* Progress summary */}
//       <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
//         <div className="flex items-center justify-between mb-3">
//           <span className="text-sm font-medium text-slate-500">Supply Chain Progress</span>
//           <span className="text-sm font-semibold text-slate-700">
//             {completedCount}/{steps.length} stages
//           </span>
//         </div>
//         <div className="w-full bg-slate-100 rounded-full h-2">
//           <div
//             className="bg-teal-500 h-2 rounded-full transition-all duration-700"
//             style={{ width: `${progressPct}%` }}
//           />
//         </div>
//       </div>

//       {/* Timeline */}
//       <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
//         <div className="px-6 py-5 border-b border-slate-100">
//           <h2 className="text-base font-semibold text-slate-800">Distribution Path</h2>
//         </div>
//         <div className="divide-y divide-slate-50">
//           {steps.map((step, idx) => (
//             <div key={idx} className="px-6 py-5 flex items-start gap-4">
//               {/* Icon + connector */}
//               <div className="flex flex-col items-center">
//                 <div
//                   className={`w-10 h-10 rounded-full flex items-center justify-center flex-shrink-0 ${
//                     step.status === "completed"
//                       ? "bg-teal-50 text-teal-600 ring-2 ring-teal-200"
//                       : "bg-slate-100 text-slate-400 ring-2 ring-slate-200"
//                   }`}
//                 >
//                   {step.icon}
//                 </div>
//                 {idx < steps.length - 1 && (
//                   <div
//                     className={`w-px h-8 mt-2 ${
//                       step.status === "completed" ? "bg-teal-200" : "bg-slate-200"
//                     }`}
//                   />
//                 )}
//               </div>

//               {/* Content */}
//               <div className="flex-1 min-w-0 pb-1">
//                 <div className="flex items-center gap-2 flex-wrap">
//                   <span className="text-xs font-semibold uppercase tracking-widest text-slate-400">
//                     Stage {idx + 1}
//                   </span>
//                   {step.status === "completed" ? (
//                     <CheckCircle2 className="w-3.5 h-3.5 text-teal-500" />
//                   ) : (
//                     <Clock className="w-3.5 h-3.5 text-slate-400" />
//                   )}
//                 </div>
//                 <p className="mt-0.5 text-sm font-semibold text-slate-700">{step.title}</p>
//                 <p
//                   className={`text-sm ${
//                     step.status === "completed" ? "text-slate-600" : "text-slate-400 italic"
//                   }`}
//                 >
//                   {step.subtitle}
//                 </p>
//                 {step.detail && (
//                   <p className="text-xs text-slate-400 mt-0.5">{step.detail}</p>
//                 )}
//                 {step.date && (
//                   <p className="text-xs font-medium text-teal-600 mt-1">{step.date}</p>
//                 )}
//               </div>

//               <ChevronRight className="w-4 h-4 text-slate-300 flex-shrink-0 mt-3" />
//             </div>
//           ))}
//         </div>
//       </div>

//       {/* Production & Expiry */}
//       <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
//         <InfoCard
//           label="Production Date"
//           value={formatDate(data.production_date)}
//           color="blue"
//         />
//         <InfoCard
//           label="Expiry Date"
//           value={formatDate(data.expiry_date)}
//           color={isExpiringSoon(data.expiry_date) ? "amber" : "green"}
//           badge={isExpiringSoon(data.expiry_date) ? "Expiring Soon" : "Valid"}
//         />
//       </div>

//       {/* Patients */}
//       {data.packs_sold_to && data.packs_sold_to.length > 0 && (
//         <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
//           <div className="px-6 py-5 border-b border-slate-100 flex items-center gap-2">
//             <Users className="w-4 h-4 text-teal-600" />
//             <h2 className="text-base font-semibold text-slate-800">
//               Patients Dispensed To
//             </h2>
//             <span className="ml-auto bg-teal-50 text-teal-700 text-xs font-semibold px-2.5 py-0.5 rounded-full">
//               {data.packs_sold_to.length}
//             </span>
//           </div>
//           <ul className="divide-y divide-slate-50">
//             {data.packs_sold_to.map((name, i) => (
//               <li key={i} className="px-6 py-3.5 flex items-center gap-3">
//                 <div className="w-8 h-8 rounded-full bg-slate-100 flex items-center justify-center flex-shrink-0">
//                   <span className="text-xs font-semibold text-slate-500">
//                     {name
//                       .split(" ")
//                       .slice(0, 2)
//                       .map((n) => n[0])
//                       .join("")}
//                   </span>
//                 </div>
//                 <span className="text-sm text-slate-700 font-medium">{name}</span>
//               </li>
//             ))}
//           </ul>
//         </div>
//       )}
//     </div>
//   );
// }

// function isExpiringSoon(dateStr: string): boolean {
//   const expiry = new Date(dateStr);
//   const now = new Date();
//   const sixMonths = 6 * 30 * 24 * 60 * 60 * 1000;
//   return expiry.getTime() - now.getTime() < sixMonths;
// }

// interface InfoCardProps {
//   label: string;
//   value: string;
//   color: "blue" | "green" | "amber";
//   badge?: string;
// }

// function InfoCard({ label, value, color, badge }: InfoCardProps) {
//   const colorMap = {
//     blue: "bg-blue-50 text-blue-700 border-blue-100",
//     green: "bg-emerald-50 text-emerald-700 border-emerald-100",
//     amber: "bg-amber-50 text-amber-700 border-amber-100",
//   };
//   const badgeMap = {
//     blue: "bg-blue-100 text-blue-700",
//     green: "bg-emerald-100 text-emerald-700",
//     amber: "bg-amber-100 text-amber-700",
//   };

//   return (
//     <div className={`rounded-2xl border p-5 ${colorMap[color]}`}>
//       <p className="text-xs font-semibold uppercase tracking-widest opacity-60">{label}</p>
//       <p className="mt-1 text-base font-semibold">{value}</p>
//       {badge && (
//         <span className={`mt-2 inline-block text-xs font-semibold px-2 py-0.5 rounded-full ${badgeMap[color]}`}>
//           {badge}
//         </span>
//       )}
//     </div>
//   );
// }

import {
  Factory,
  Warehouse,
  Store,
  Users,
  CheckCircle2,
  Clock,
  ChevronRight,
} from "lucide-react";
import type { MedicinePathData } from "../data/requester";

interface Props {
  data: MedicinePathData;
}

interface Step {
  icon: React.ReactNode;
  title: string;
  subtitle?: string;
  date?: string;
  status: "completed" | "pending";
  detail?: string;
}

function formatDate(dateStr: string): string {
  return new Date(dateStr).toLocaleDateString("en-GB", {
    day: "2-digit",
    month: "long",
    year: "numeric",
  });
}

export default function TrackingTimeline({ data }: Props) {
  const steps: Step[] = [
    {
      icon: <Factory className="w-5 h-5" />,
      title: "Manufacturing",
      subtitle: data.creation_factory,
      date: formatDate(data.production_date),
      status: "completed",
      detail: data.factory_location,
    },
    {
      icon: <Warehouse className="w-5 h-5" />,
      title: "Central Stock",
      subtitle: data.stock_shipped_to ?? "Not yet dispatched",
      detail: data.stock_location, 
      status: data.stock_shipped_to ? "completed" : "pending",
    },
    {
      icon: <Store className="w-5 h-5" />,
      title: "Pharmacy",
      subtitle: data.pharmacy_shipped_to ?? "Not yet dispatched",
      detail: data.pharmacy_location,
      status: data.pharmacy_shipped_to ? "completed" : "pending",
    },
    {
      icon: <Users className="w-5 h-5" />,
      title: "Patients",
      subtitle:
        data.packs_sold_to && data.packs_sold_to.length > 0
          ? `${data.packs_sold_to.length} patients have taken from it`
          : "No packs sold yet",
      status: data.packs_sold_to && data.packs_sold_to.length > 0 ? "completed" : "pending",
    },
  ];

  const completedCount = steps.filter((s) => s.status === "completed").length;
  const progressPct = (completedCount / steps.length) * 100;

  return (
    <div className="space-y-8">
      {/* Progress summary */}
      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
        <div className="flex items-center justify-between mb-3">
          <span className="text-sm font-medium text-slate-500">Supply Chain Progress</span>
          <span className="text-sm font-semibold text-slate-700">
            {completedCount}/{steps.length} stages
          </span>
        </div>
        <div className="w-full bg-slate-100 rounded-full h-2">
          <div
            className="bg-teal-500 h-2 rounded-full transition-all duration-700"
            style={{ width: `${progressPct}%` }}
          />
        </div>
      </div>

      {/* Timeline */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-6 py-5 border-b border-slate-100">
          <h2 className="text-base font-semibold text-slate-800">Distribution Path</h2>
        </div>
        <div className="divide-y divide-slate-50">
          {steps.map((step, idx) => (
            <div key={idx} className="px-6 py-5 flex items-start gap-4">
              {/* Icon + connector */}
              <div className="flex flex-col items-center">
                <div
                  className={`w-10 h-10 rounded-full flex items-center justify-center flex-shrink-0 ${
                    step.status === "completed"
                      ? "bg-teal-50 text-teal-600 ring-2 ring-teal-200"
                      : "bg-slate-100 text-slate-400 ring-2 ring-slate-200"
                  }`}
                >
                  {step.icon}
                </div>
                {idx < steps.length - 1 && (
                  <div
                    className={`w-px h-8 mt-2 ${
                      step.status === "completed" ? "bg-teal-200" : "bg-slate-200"
                    }`}
                  />
                )}
              </div>

              {/* Content */}
              <div className="flex-1 min-w-0 pb-1">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="text-xs font-semibold uppercase tracking-widest text-slate-400">
                    Stage {idx + 1}
                  </span>
                  {step.status === "completed" ? (
                    <CheckCircle2 className="w-3.5 h-3.5 text-teal-500" />
                  ) : (
                    <Clock className="w-3.5 h-3.5 text-slate-400" />
                  )}
                </div>
                <p className="mt-0.5 text-sm font-semibold text-slate-700">{step.title}</p>
                <p
                  className={`text-sm ${
                    step.status === "completed" ? "text-slate-600" : "text-slate-400 italic"
                  }`}
                >
                  {step.subtitle}
                </p>
                {step.detail && (
                  <p className="text-xs text-slate-400 mt-0.5">{step.detail}</p>
                )}
                {step.date && (
                  <p className="text-xs font-medium text-teal-600 mt-1">{step.date}</p>
                )}
              </div>

              <ChevronRight className="w-4 h-4 text-slate-300 flex-shrink-0 mt-3" />
            </div>
          ))}
        </div>
      </div>

      {/* Production & Expiry */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <InfoCard
          label="Production Date"
          value={formatDate(data.production_date)}
          color="blue"
        />
        <InfoCard
          label="Expiry Date"
          value={formatDate(data.expiry_date)}
          color="green"
          badge=""
        />
      </div>

      {/* Patients */}
      {data.packs_sold_to && data.packs_sold_to.length > 0 && (
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
          <div className="px-6 py-5 border-b border-slate-100 flex items-center gap-2">
            <Users className="w-4 h-4 text-teal-600" />
            <h2 className="text-base font-semibold text-slate-800">
              Patients Dispensed To
            </h2>
            <span className="ml-auto bg-teal-50 text-teal-700 text-xs font-semibold px-2.5 py-0.5 rounded-full">
              {data.packs_sold_to.length}
            </span>
          </div>
          <ul className="divide-y divide-slate-50">
            {data.packs_sold_to.map((name, i) => (
              <li key={i} className="px-6 py-3.5 flex items-center gap-3">
                <div className="w-8 h-8 rounded-full bg-slate-100 flex items-center justify-center flex-shrink-0">
                  <span className="text-xs font-semibold text-slate-500">
                    {name
                      .split(" ")
                      .slice(0, 2)
                      .map((n) => n[0])
                      .join("")}
                  </span>
                </div>
                <span className="text-sm text-slate-700 font-medium">{name}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function isExpiringSoon(dateStr: string): boolean {
  const expiry = new Date(dateStr);
  const now = new Date();
  const sixMonths = 6 * 30 * 24 * 60 * 60 * 1000;
  return false;
}

interface InfoCardProps {
  label: string;
  value: string;
  color: "blue" | "green" | "amber";
  badge?: string;
}

function InfoCard({ label, value, color, badge }: InfoCardProps) {
  const colorMap = {
    blue: "bg-blue-50 text-blue-700 border-blue-100",
    green: "bg-emerald-50 text-emerald-700 border-emerald-100",
    amber: "bg-amber-50 text-amber-700 border-amber-100",
  };
  const badgeMap = {
    blue: "bg-blue-100 text-blue-700",
    green: "bg-emerald-100 text-emerald-700",
    amber: "bg-amber-100 text-amber-700",
  };

  return (
    <div className={`rounded-2xl border p-5 ${colorMap[color]}`}>
      <p className="text-xs font-semibold uppercase tracking-widest opacity-60">{label}</p>
      <p className="mt-1 text-base font-semibold">{value}</p>
      {badge && (
        <span className={`mt-2 inline-block text-xs font-semibold px-2 py-0.5 rounded-full ${badgeMap[color]}`}>
          {badge}
        </span>
      )}
    </div>
  );
}