import json
from datetime import date
from unittest.mock import patch
from django.test import SimpleTestCase, Client
from django.urls import reverse

class TrackMedicineBoxViewTests(SimpleTestCase):
    def setUp(self):
        self.client = Client()
        self.url = reverse('track_box')

    def test_method_not_allowed(self):
        """Test that GET requests are rejected with 405"""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 405)
        self.assertEqual(response.json(), {"error": "Method not allowed. Use POST."})

    def test_missing_serial_number(self):
        """Test POST request without serial_number in body"""
        response = self.client.post(self.url, data=json.dumps({}), content_type='application/json')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json(), {"error": "serial_number is required"})

    def test_invalid_json(self):
        """Test POST request with invalid JSON"""
        response = self.client.post(self.url, data="invalid json", content_type='application/json')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json(), {"error": "Invalid JSON"})

    @patch('handler.views.get_first_three_steps')
    def test_serial_number_not_found(self, mock_get_first_three_steps):
        """Test when serial number is not found in carton_custody"""
        mock_get_first_three_steps.return_value = None
        
        response = self.client.post(
            self.url,
            data=json.dumps({"serial_number": "12345"}),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json(), {"error": "Serial number not found in custody records"})
        mock_get_first_three_steps.assert_called_once_with("12345")

    @patch('handler.views.get_first_three_steps')
    @patch('handler.views.get_medicine_data')
    def test_medicine_data_not_found(self, mock_get_medicine_data, mock_get_first_three_steps):
        """Test when serial number exists in custody but not in medicine records"""
        mock_get_first_three_steps.return_value = (1, 2, 3)
        mock_get_medicine_data.return_value = None
        
        response = self.client.post(
            self.url,
            data=json.dumps({"serial_number": "12345"}),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json(), {"error": "Medicine data not found for the given serial number"})

    @patch('handler.views.get_first_three_steps')
    @patch('handler.views.get_medicine_data')
    @patch('handler.views.get_factory_data')
    @patch('handler.views.get_stock_data')
    @patch('handler.views.get_pharmacy_data')
    @patch('handler.views.get_patients_data')
    def test_successful_tracking(self, mock_get_patients, mock_get_pharmacy, 
                                 mock_get_stock, mock_get_factory, 
                                 mock_get_medicine, mock_get_first_three_steps):
        """Test successful tracking with all data present"""
        mock_get_first_three_steps.return_value = (1, 2, 3)
        mock_get_medicine.return_value = ("Paracetamol", "Acetaminophen", date(2023, 1, 1), date(2025, 1, 1), 50)
        mock_get_factory.return_value = ("PharmaCorp", "Cairo")
        mock_get_stock.return_value = ("Main Stock", "Giza")
        mock_get_pharmacy.return_value = ("Health Care Pharmacy", "Alexandria")
        mock_get_patients.return_value = ["John Doe", "Jane Doe"]
        
        response = self.client.post(
            self.url,
            data=json.dumps({"serial_number": "12345"}),
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 200)
        expected_data = {
            "medicine_name": "Paracetamol",
            "effective_ingredient": "Acetaminophen",
            "number_of_packs": 50,
            "factory": "PharmaCorp",
            "production_place": "Cairo",
            "production_date": "2023-01-01",
            "expiry_date": "2025-01-01",
            "stock": "Main Stock",
            "stock_place": "Giza",
            "pharmacy": "Health Care Pharmacy",
            "pharmacy_place": "Alexandria",
            "patients": ["John Doe", "Jane Doe"]
        }
        self.assertEqual(response.json(), expected_data)

    @patch('handler.views.get_first_three_steps')
    @patch('handler.views.get_medicine_data')
    @patch('handler.views.get_factory_data')
    @patch('handler.views.get_stock_data')
    @patch('handler.views.get_pharmacy_data')
    @patch('handler.views.get_patients_data')
    def test_missing_stock_and_pharmacy(self, mock_get_patients, mock_get_pharmacy, 
                                        mock_get_stock, mock_get_factory, 
                                        mock_get_medicine, mock_get_first_three_steps):
        """Test tracking where box hasn't reached stock or pharmacy yet"""
        mock_get_first_three_steps.return_value = (1, None, None)
        mock_get_medicine.return_value = ("Aspirin", "Salicylic Acid", date(2023, 5, 1), date(2026, 5, 1), 100)
        mock_get_factory.return_value = ("MediCorp", "Aswan")
        mock_get_patients.return_value = []
        
        response = self.client.post(
            self.url,
            data=json.dumps({"serial_number": "67890"}),
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 200)
        expected_data = {
            "medicine_name": "Aspirin",
            "effective_ingredient": "Salicylic Acid",
            "number_of_packs": 100,
            "factory": "MediCorp",
            "production_place": "Aswan",
            "production_date": "2023-05-01",
            "expiry_date": "2026-05-01",
        }
        self.assertEqual(response.json(), expected_data)
        
        mock_get_stock.assert_not_called()
        mock_get_pharmacy.assert_not_called()
