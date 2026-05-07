// export interface MedicinePathData {
//   creation_factory: string;
//   factory_location: string;
//   production_date: string;
//   expiry_date: string;
//   stock_shipped_to?: string;
//   shipped_to_stock_date?: string;
//   pharmacy_shipped_to?: string;
//   shipped_to_pharmacy_date?: string;
//   packs_sold_to?: string[];
// }

// const dataset: Record<string, MedicinePathData> = {
//   "MED-2024-001-XA": {
//     creation_factory: "Al-Nile Pharmaceuticals",
//     factory_location: "Industrial Zone B, Cairo, Egypt",
//     production_date: "2024-02-15",
//     expiry_date: "2026-02-14",
//     stock_shipped_to: "Central Medical Warehouse — Cairo",
//     shipped_to_stock_date: "2024-03-01",
//     pharmacy_shipped_to: "Al-Salam Pharmacy — Nasr City",
//     shipped_to_pharmacy_date: "2024-04-10",
//     packs_sold_to: ["Ahmed Mohamed Ali", "Sara Hassan Mahmoud", "Khaled Ibrahim Youssef"],
//   },
//   "MED-2024-002-XB": {
//     creation_factory: "Delta Bio-Pharma",
//     factory_location: "Free Zone, Alexandria, Egypt",
//     production_date: "2024-01-20",
//     expiry_date: "2026-01-19",
//     stock_shipped_to: "North Regional Depot — Alexandria",
//     shipped_to_stock_date: "2024-02-05",
//     pharmacy_shipped_to: "Life Care Pharmacy — Smouha",
//     shipped_to_pharmacy_date: "2024-03-18",
//     packs_sold_to: ["Fatima Zahra El-Sayed", "Omar Tarek Nour"],
//   },
//   "MED-2024-003-XC": {
//     creation_factory: "EgyPharma Industries",
//     factory_location: "10th of Ramadan City, Sharqia, Egypt",
//     production_date: "2024-03-10",
//     expiry_date: "2027-03-09",
//     stock_shipped_to: "East Regional Depot — Zagazig",
//     shipped_to_stock_date: "2024-03-28",
//   },
//   "MED-2024-004-XD": {
//     creation_factory: "Misr Pharma Group",
//     factory_location: "Borg El Arab, Alexandria, Egypt",
//     production_date: "2024-04-05",
//     expiry_date: "2026-10-04",
//   },
// };

// export function lookupMedicine(serial: string): MedicinePathData | null {
//   return dataset[serial.toUpperCase().trim()] ?? null;
// }

// export const sampleSerials = Object.keys(dataset);

export interface MedicinePathData {
  creation_factory: string;
  factory_location: string;
  production_date: string;
  expiry_date: string;
  stock_shipped_to?: string;
  shipped_to_stock_date?: string;
  pharmacy_shipped_to?: string;
  shipped_to_pharmacy_date?: string;
  packs_sold_to?: string[];
}

/**
 * Fetches the medicine trace history from the Django backend.
 * Note: Because this makes a network request, it is now an `async` function 
 * and returns a Promise.
 */
export async function lookupMedicine(serial: string): Promise<MedicinePathData | null> {
  try {
    // Make sure the URL matches where your Django server is running
    const response = await fetch('http://localhost:8000/api/track-box/', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      // Send the serial exactly how the Django view expects it
      body: JSON.stringify({ serial_number: serial.trim() }), 
    });

    if (!response.ok) {
      if (response.status === 404) {
        console.warn(`Box with serial ${serial} not found.`);
        return null;
      }
      throw new Error(`HTTP error! status: ${response.status}`);
    }

    const data = await response.json();

    // Map the Django JSON response back to your React interface keys
    return {
      creation_factory: data.factory,
      factory_location: data.production_place,
      production_date: data.production_date,
      expiry_date: data.expiry_date,
      stock_shipped_to: data.stock,
      shipped_to_stock_date: data.date_of_moving_to_stock,
      pharmacy_shipped_to: data.pharmacy,
      shipped_to_pharmacy_date: data.date_of_moving_to_pharmacy,
      packs_sold_to: data.patients,
    };
    
  } catch (error) {
    console.error("Failed to fetch medicine trace data:", error);
    return null;
  }
}

// I swapped your hardcoded serials for the ones we seeded in the MySQL database
// so you can easily test the different lifecycle stages!
export const sampleSerials = [
  "SN-PAN-0001", // Fully dispensed to 3 patients
  "SN-PAN-0002", // Sitting in a Pharmacy
  "SN-PAN-0003", // Sitting in Stock/Warehouse
  "SN-AMX-0002", // Fresh out of the Factory
];