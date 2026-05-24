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

/**
 * Fetches the medicine trace history from the Django backend.
 */
export async function lookupMedicine(serial: string): Promise<MedicinePathData | null> {
  try {
    // IMPORTANT: Make sure this URL matches what you set in your Django urls.py
    // It might be 'http://localhost:8000/track_medicine_box/' depending on your routing
    const apiUrl = import.meta.env.VITE_API_URL || 'http://localhost:8002';
    const response = await fetch(`${apiUrl}/api/track-box/`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      // Send the serial exactly how the Django view expects it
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

    // Map the new Django JSON response back to your React interface keys
    return {
      medicine_name: data.medicine_name,
      effective_ingredient: data.effective_ingredient,
      number_of_packs: data.number_of_packs,
      
      creation_factory: data.factory,
      factory_location: data.production_place,
      production_date: data.production_date,
      expiry_date: data.expiry_date,
      
      // These will naturally be undefined if the backend didn't send them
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

// Dummy serials for testing different lifecycle stages
export const sampleSerials = [
];