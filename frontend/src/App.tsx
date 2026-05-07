// // import { useState } from "react";
// // import {
// //   Search,
// //   ShieldCheck,
// //   ScanLine,
// //   AlertCircle,
// //   Loader2,
// //   FlaskConical,
// //   ChevronDown,
// // } from "lucide-react";
// // import { lookupMedicine, sampleSerials, type MedicinePathData } from "./data/requester";
// // import TrackingTimeline from "./components/TrackingTimeline";

// // type Status = "idle" | "loading" | "found" | "not_found";

// // export default function App() {
// //   const [serial, setSerial] = useState("");
// //   const [status, setStatus] = useState<Status>("idle");
// //   const [result, setResult] = useState<MedicinePathData | null>(null);
// //   const [showSamples, setShowSamples] = useState(false);

// //   function handleSearch(e: React.FormEvent) {
// //     e.preventDefault();
// //     if (!serial.trim()) return;

// //     setStatus("loading");
// //     setResult(null);

// //   try {
// //   // We await the network request to finish
// //   const data = await lookupMedicine(serial);
  
// //   if (data) {
// //     setResult(data);
// //     setStatus("found");
// //   } else {
// //     setStatus("not_found");
// //   }
// // } catch (error) {
// //   // Good practice to handle potential network errors
// //   console.error("Search failed:", error);
// //   setStatus("not_found"); 
// // }

// // }

// //   function useSample(s: string) {
// //     setSerial(s);
// //     setShowSamples(false);
// //     setStatus("idle");
// //     setResult(null);
// //   }
// import { useState } from "react";
// import {
//   Search,
//   ShieldCheck,
//   ScanLine,
//   AlertCircle,
//   Loader2,
//   FlaskConical,
//   ChevronDown,
// } from "lucide-react";
// import { lookupMedicine, sampleSerials, type MedicinePathData } from "./data/requester";
// import TrackingTimeline from "./components/TrackingTimeline";

// type Status = "idle" | "loading" | "found" | "not_found";

// export default function App() {
//   const [serial, setSerial] = useState("");
//   const [status, setStatus] = useState<Status>("idle");
//   const [result, setResult] = useState<MedicinePathData | null>(null);
//   const [showSamples, setShowSamples] = useState(false);

//   // Added 'async' right here before the function keyword
//   async function handleSearch(e: React.FormEvent) {
//     e.preventDefault();
//     if (!serial.trim()) return;

//     setStatus("loading");
//     setResult(null);

//     try {
//       // Because handleSearch is now async, we can safely await the network request
//       const data = await lookupMedicine(serial);
      
//       if (data) {
//         setResult(data);
//         setStatus("found");
//       } else {
//         setStatus("not_found");
//       }
//     } catch (error) {
//       // Good practice to handle potential network errors
//       console.error("Search failed:", error);
//       setStatus("not_found"); 
//     }
//   }

//   function useSample(s: string) {
//     setSerial(s);
//     setShowSamples(false);
//     setStatus("idle");
//     setResult(null);
//   }

//   return (
//     <div className="min-h-screen bg-slate-50 flex flex-col">
//       {/* Top nav */}
//       <header className="bg-white border-b border-slate-200 sticky top-0 z-20">
//         <div className="max-w-5xl mx-auto px-4 sm:px-6 h-16 flex items-center gap-3">
//           <div className="w-8 h-8 bg-teal-600 rounded-lg flex items-center justify-center flex-shrink-0">
//             <FlaskConical className="w-4 h-4 text-white" />
//           </div>
//           <div>
//             <p className="text-[11px] font-semibold text-teal-600 uppercase tracking-widest leading-none">
//               Pharmaceutical Supply Chain
//             </p>
//             <p className="text-sm font-bold text-slate-800 leading-tight">
//               PharmaStream
//             </p>
//           </div>
//           <div className="ml-auto flex items-center gap-2">
//             <ShieldCheck className="w-4 h-4 text-teal-500" />
//             <span className="text-xs font-semibold text-teal-600 hidden sm:block">
//               Authorized Access
//             </span>
//           </div>
//         </div>
//       </header>

//       <main className="flex-1 max-w-5xl mx-auto w-full px-4 sm:px-6 py-10 space-y-8">
//         {/* Hero */}
//         <div className="text-center space-y-2">
//           <div className="inline-flex items-center gap-2 bg-teal-50 text-teal-700 text-xs font-semibold px-3 py-1.5 rounded-full border border-teal-200">
//             <ScanLine className="w-3.5 h-3.5" />
//             Box Serial Lookup
//           </div>
//           <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
//             Trace a Medicine Box
//           </h1>
//           <p className="text-slate-500 text-sm max-w-md mx-auto">
//             Enter the unique serial number printed on the medicine box to retrieve its
//             complete supply chain history.
//           </p>
//         </div>

//         {/* Search form */}
//         <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-4">
//           <form onSubmit={handleSearch} className="flex gap-3">
//             <div className="relative flex-1">
//               <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
//               <input
//                 type="text"
//                 value={serial}
//                 onChange={(e) => setSerial(e.target.value)}
//                 placeholder="e.g. MED-2024-001-XA"
//                 className="w-full pl-10 pr-4 py-3 rounded-xl border border-slate-300 bg-slate-50 text-slate-800 text-sm font-mono placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-teal-500 focus:border-teal-500 transition"
//               />
//             </div>
//             <button
//               type="submit"
//               disabled={!serial.trim() || status === "loading"}
//               className="bg-teal-600 hover:bg-teal-700 disabled:bg-slate-300 disabled:cursor-not-allowed text-white text-sm font-semibold px-5 py-3 rounded-xl transition-colors flex items-center gap-2 whitespace-nowrap"
//             >
//               {status === "loading" ? (
//                 <Loader2 className="w-4 h-4 animate-spin" />
//               ) : (
//                 <Search className="w-4 h-4" />
//               )}
//               {status === "loading" ? "Searching..." : "Trace Box"}
//             </button>
//           </form>

//           {/* Sample serials toggle */}
//           <div>
//             <button
//               type="button"
//               onClick={() => setShowSamples((v) => !v)}
//               className="text-xs text-slate-400 hover:text-slate-600 flex items-center gap-1 transition-colors"
//             >
//               <ChevronDown
//                 className={`w-3.5 h-3.5 transition-transform duration-200 ${showSamples ? "rotate-180" : ""}`}
//               />
//               Try a sample serial number
//             </button>
//             {showSamples && (
//               <div className="mt-2 flex flex-wrap gap-2">
//                 {sampleSerials.map((s) => (
//                   <button
//                     key={s}
//                     type="button"
//                     onClick={() => useSample(s)}
//                     className="font-mono text-xs bg-slate-100 hover:bg-teal-50 hover:text-teal-700 text-slate-600 border border-slate-200 hover:border-teal-200 px-3 py-1.5 rounded-lg transition-colors"
//                   >
//                     {s}
//                   </button>
//                 ))}
//               </div>
//             )}
//           </div>
//         </div>

//         {/* Not found state */}
//         {status === "not_found" && (
//           <div className="bg-red-50 border border-red-200 rounded-2xl p-6 flex items-start gap-4">
//             <AlertCircle className="w-5 h-5 text-red-500 flex-shrink-0 mt-0.5" />
//             <div>
//               <p className="text-sm font-semibold text-red-700">Serial Number Not Found</p>
//               <p className="text-sm text-red-500 mt-0.5">
//                 No medicine box matching{" "}
//                 <span className="font-mono font-bold">{serial.toUpperCase().trim()}</span>{" "}
//                 was found in the registry. Please verify the serial number and try again.
//               </p>
//             </div>
//           </div>
//         )}

//         {/* Found state */}
//         {status === "found" && result && (
//           <div className="space-y-4">
//             <div className="flex items-start justify-between gap-4 flex-wrap">
//               <div>
//                 <p className="text-xs text-slate-400 font-semibold uppercase tracking-widest">
//                   Results for
//                 </p>
//                 <p className="font-mono text-xl font-bold text-slate-800">
//                   {serial.toUpperCase().trim()}
//                 </p>
//               </div>
//               <div className="text-right">
//                 <p className="text-xs text-slate-400">Manufactured by</p>
//                 <p className="text-sm font-semibold text-slate-700">{result.creation_factory}</p>
//                 <p className="text-xs text-slate-400">{result.factory_location}</p>
//               </div>
//             </div>

//             <TrackingTimeline data={result} />
//           </div>
//         )}

//         {/* Idle state */}
//         {status === "idle" && (
//           <div className="text-center py-16 text-slate-300 space-y-3">
//             <ScanLine className="w-10 h-10 mx-auto" />
//             <p className="text-sm text-slate-400">
//               Enter a serial number above to begin tracing
//             </p>
//           </div>
//         )}
//       </main>

//       <footer className="border-t border-slate-200 bg-white mt-auto">
//         <div className="max-w-5xl mx-auto px-4 sm:px-6 py-4 flex flex-col sm:flex-row items-center justify-between gap-2">
//           <p className="text-xs text-slate-400">
//             PharmaStream — Medicine Supply Chain Tracking System
//           </p>
//           <p className="text-xs text-slate-300">For authorized personnel only</p>
//         </div>
//       </footer>
//     </div>
//   );
// }

import { useState } from "react";
import {
  Search,
  ShieldCheck,
  ScanLine,
  AlertCircle,
  Loader2,
  FlaskConical,
  ChevronDown,
} from "lucide-react";
import { lookupMedicine, sampleSerials, type MedicinePathData } from "./data/requester";
import TrackingTimeline from "./components/TrackingTimeline";

type Status = "idle" | "loading" | "found" | "not_found";

export default function App() {
  const [serial, setSerial] = useState("");
  const [status, setStatus] = useState<Status>("idle");
  const [result, setResult] = useState<MedicinePathData | null>(null);
  const [showSamples, setShowSamples] = useState(false);

  // Async function to handle the network request to Django
  async function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!serial.trim()) return;

    setStatus("loading");
    setResult(null);

    try {
      const data = await lookupMedicine(serial);
      
      if (data) {
        setResult(data);
        setStatus("found");
      } else {
        setStatus("not_found");
      }
    } catch (error) {
      console.error("Search failed:", error);
      setStatus("not_found"); 
    }
  }

  function useSample(s: string) {
    setSerial(s);
    setShowSamples(false);
    setStatus("idle");
    setResult(null);
  }

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      {/* Top nav */}
      <header className="bg-white border-b border-slate-200 sticky top-0 z-20">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 h-16 flex items-center gap-3">
          <div className="w-8 h-8 bg-teal-600 rounded-lg flex items-center justify-center flex-shrink-0">
            <FlaskConical className="w-4 h-4 text-white" />
          </div>
          <div>
            <p className="text-[11px] font-semibold text-teal-600 uppercase tracking-widest leading-none">
              Pharmaceutical Supply Chain
            </p>
            <p className="text-sm font-bold text-slate-800 leading-tight">
              PharmaStream
            </p>
          </div>
          <div className="ml-auto flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-teal-500" />
            <span className="text-xs font-semibold text-teal-600 hidden sm:block">
              Authorized Access
            </span>
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-5xl mx-auto w-full px-4 sm:px-6 py-10 space-y-8">
        {/* Hero */}
        <div className="text-center space-y-2">
          <div className="inline-flex items-center gap-2 bg-teal-50 text-teal-700 text-xs font-semibold px-3 py-1.5 rounded-full border border-teal-200">
            <ScanLine className="w-3.5 h-3.5" />
            Box Serial Lookup
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
            Trace a Medicine Box
          </h1>
          <p className="text-slate-500 text-sm max-w-md mx-auto">
            Enter the unique serial number printed on the medicine box to retrieve its
            complete supply chain history.
          </p>
        </div>

        {/* Search form */}
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-4">
          <form onSubmit={handleSearch} className="flex gap-3">
            <div className="relative flex-1">
              <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
              <input
                type="text"
                value={serial}
                onChange={(e) => setSerial(e.target.value)}
                placeholder="e.g. SN-PAN-0001"
                className="w-full pl-10 pr-4 py-3 rounded-xl border border-slate-300 bg-slate-50 text-slate-800 text-sm font-mono placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-teal-500 focus:border-teal-500 transition"
              />
            </div>
            <button
              type="submit"
              disabled={!serial.trim() || status === "loading"}
              className="bg-teal-600 hover:bg-teal-700 disabled:bg-slate-300 disabled:cursor-not-allowed text-white text-sm font-semibold px-5 py-3 rounded-xl transition-colors flex items-center gap-2 whitespace-nowrap"
            >
              {status === "loading" ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Search className="w-4 h-4" />
              )}
              {status === "loading" ? "Searching..." : "Trace Box"}
            </button>
          </form>

          {/* Sample serials toggle */}
          {/* <div>
            <button
              type="button"
              onClick={() => setShowSamples((v) => !v)}
              className="text-xs text-slate-400 hover:text-slate-600 flex items-center gap-1 transition-colors"
            >
              <ChevronDown
                className={`w-3.5 h-3.5 transition-transform duration-200 ${showSamples ? "rotate-180" : ""}`}
              />
              Try a sample serial number
            </button>
            {showSamples && (
              <div className="mt-2 flex flex-wrap gap-2">
                {sampleSerials.map((s) => (
                  <button
                    key={s}
                    type="button"
                    onClick={() => useSample(s)}
                    className="font-mono text-xs bg-slate-100 hover:bg-teal-50 hover:text-teal-700 text-slate-600 border border-slate-200 hover:border-teal-200 px-3 py-1.5 rounded-lg transition-colors"
                  >
                    {s}
                  </button>
                ))}
              </div>
            )}
          </div> */}
        </div>

        {/* Not found state */}
        {status === "not_found" && (
          <div className="bg-red-50 border border-red-200 rounded-2xl p-6 flex items-start gap-4">
            <AlertCircle className="w-5 h-5 text-red-500 flex-shrink-0 mt-0.5" />
            <div>
              <p className="text-sm font-semibold text-red-700">Serial Number Not Found</p>
              <p className="text-sm text-red-500 mt-0.5">
                No medicine box matching{" "}
                <span className="font-mono font-bold">{serial.toUpperCase().trim()}</span>{" "}
                was found in the registry. Please verify the serial number and try again.
              </p>
            </div>
          </div>
        )}

        {/* Found state - UPDATED to show new medicine data */}
        {status === "found" && result && (
          <div className="space-y-4">
            <div className="flex items-start justify-between gap-4 flex-wrap bg-white p-6 rounded-2xl border border-slate-200 shadow-sm">
              <div>
                <p className="text-xs text-slate-400 font-semibold uppercase tracking-widest mb-1">
                  Serial Number
                </p>
                <p className="font-mono text-xl font-bold text-slate-800">
                  {serial.toUpperCase().trim()}
                </p>
                
                {/* New Medicine Data Display */}
                <div className="mt-4 space-y-1">
                  <p className="text-lg font-bold text-teal-700">
                    {result.medicine_name}
                  </p>
                  <p className="text-sm text-slate-600">
                    <span className="font-semibold">Ingredient:</span> {result.effective_ingredient}
                  </p>
                  <p className="text-sm text-slate-600">
                    <span className="font-semibold">Contains:</span> {result.number_of_packs} Units
                  </p>
                </div>
              </div>
              
              <div className="text-right">
                <p className="text-xs text-slate-400 mb-1">Manufactured by</p>
                <p className="text-sm font-semibold text-slate-700">{result.creation_factory}</p>
                <p className="text-xs text-slate-400">{result.factory_location}</p>
              </div>
            </div>

            <TrackingTimeline data={result} />
          </div>
        )}

        {/* Idle state */}
        {status === "idle" && (
          <div className="text-center py-16 text-slate-300 space-y-3">
            <ScanLine className="w-10 h-10 mx-auto" />
            <p className="text-sm text-slate-400">
              Enter a serial number above to begin tracing
            </p>
          </div>
        )}
      </main>

      <footer className="border-t border-slate-200 bg-white mt-auto">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 py-4 flex flex-col sm:flex-row items-center justify-between gap-2">
          <p className="text-xs text-slate-400">
            PharmaStream — Medicine Supply Chain Tracking System
          </p>
          <p className="text-xs text-slate-300">For authorized personnel only</p>
        </div>
      </footer>
    </div>
  );
}