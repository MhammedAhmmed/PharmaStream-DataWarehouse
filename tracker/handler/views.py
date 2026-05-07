import json
from django.http import JsonResponse
from django.db import connection
from django.views.decorators.csrf import csrf_exempt

def get_factory_data(serial_number):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT f.name, f.governorate, mb.movement_date, mb.expiry_date
            FROM medicine_boxes mb
            JOIN factories f ON mb.current_holder_id = f.id
            WHERE mb.serial_number = %s AND mb.current_holder = 'FACTORY'
            LIMIT 1
        """, [serial_number])
        return cursor.fetchone()

def get_stock_data(serial_number):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT s.name, mb.movement_date
            FROM medicine_boxes mb
            JOIN stocks s ON mb.current_holder_id = s.id
            WHERE mb.serial_number = %s AND mb.current_holder = 'STOCK'
            LIMIT 1
        """, [serial_number])
        return cursor.fetchone()

def get_pharmacy_data(serial_number):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT p.name, mb.movement_date
            FROM medicine_boxes mb
            JOIN pharmacies p ON mb.current_holder_id = p.id
            WHERE mb.serial_number = %s AND mb.current_holder = 'PHARMACY'
            LIMIT 1
        """, [serial_number])
        return cursor.fetchone()

def get_patients_data(serial_number):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT p.name
            FROM medicine_boxes mb
            JOIN patients p ON mb.current_holder_id = p.id
            WHERE mb.serial_number = %s AND mb.current_holder = 'DISPENSED'
        """, [serial_number])
        rows = cursor.fetchall()
        return [row[0] for row in rows] if rows else []

@csrf_exempt
def track_medicine_box(request):
    # 1. Handle the CORS preflight request coming from React
    if request.method == 'OPTIONS':
        response = JsonResponse({})
        response['Access-Control-Allow-Origin'] = '*'
        response['Access-Control-Allow-Methods'] = 'POST, OPTIONS'
        response['Access-Control-Allow-Headers'] = 'Content-Type'
        return response

    # 2. Handle the actual POST request
    if request.method == 'POST':
        try:
            body = json.loads(request.body)
            serial_number = body.get('serial_number')

            if not serial_number:
                return JsonResponse({"error": "serial_number is required"}, status=400)

            # Run queries synchronously
            factory_row = get_factory_data(serial_number)
            stock_row = get_stock_data(serial_number)
            pharmacy_row = get_pharmacy_data(serial_number)
            patient_names = get_patients_data(serial_number)

            if not factory_row:
                return JsonResponse({"error": "Box not found"}, status=404)

            # Build response
            response_data = {
                "factory": factory_row[0],
                "production_place": factory_row[1],
                "production_date": factory_row[2].strftime('%Y-%m-%d') if factory_row[2] else None,
                "expiry_date": factory_row[3].strftime('%Y-%m-%d') if factory_row[3] else None,
            }

            if stock_row:
                response_data["stock"] = stock_row[0]
                response_data["date_of_moving_to_stock"] = stock_row[1].strftime('%Y-%m-%d') if stock_row[1] else None

            if pharmacy_row:
                response_data["pharmacy"] = pharmacy_row[0]
                response_data["date_of_moving_to_pharmacy"] = pharmacy_row[1].strftime('%Y-%m-%d') if pharmacy_row[1] else None

            if patient_names:
                response_data["patients"] = patient_names

            # Allow React to read the POST response
            response = JsonResponse(response_data, status=200)
            response['Access-Control-Allow-Origin'] = '*' 
            return response

        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON"}, status=400)
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)

    return JsonResponse({"error": "Method not allowed. Use POST."}, status=405)