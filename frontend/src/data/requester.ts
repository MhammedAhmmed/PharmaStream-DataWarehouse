export interface MedicinePathData {
  // New medicine details from the backend
  medicine_name: string;
  effective_ingredient: string;
  number_of_packs: number;

  // Manufacturer details
  creation_factory: string;
  factory_location: string;
  production_date: string;
  expiry_date: string;

  // Optional Supply Chain details
  stock_shipped_to?: string;
  stock_location?: string;
  
  pharmacy_shipped_to?: string;
  pharmacy_location?: string;
  
  packs_sold_to?: string[];
}
export async function lookupMedicine(serial: string): Promise<MedicinePathData | null> {
  try {
    // Dynamically use the current hostname (IP or domain) the browser is visiting.
    // This allows it to work on localhost, 74.242.x.x, or any real domain automatically!
    const baseUrl = import.meta.env.VITE_API_URL || `http://${window.location.hostname}:8002`;
    
    const response = await fetch(`${baseUrl}/api/track-box/`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ serial_number: serial.trim() }), 
    });

    if (!response.ok) {
      if (response.status === 404) {
        console.warn(`Box with serial ${serial} not found in the supply chain.`);
        return null;
      }
      throw new Error(`HTTP error! status: ${response.status}`);
    }

    const data = await response.json();

    return {
      medicine_name: data.medicine_name,
      effective_ingredient: data.effective_ingredient,
      number_of_packs: data.number_of_packs,
      
      creation_factory: data.factory,
      factory_location: data.production_place,
      production_date: data.production_date,
      expiry_date: data.expiry_date,
      
      stock_shipped_to: data.stock,
      stock_location: data.stock_place,
      
      pharmacy_shipped_to: data.pharmacy,
      pharmacy_location: data.pharmacy_place,
      
      packs_sold_to: data.patients,
    };
    
  } catch (error) {
    console.error("Failed to fetch medicine trace data:", error);
    return null;
  }
}