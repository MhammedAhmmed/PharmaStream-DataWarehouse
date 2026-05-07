import json
from django.http import JsonResponse
from django.db import connection
from django.views.decorators.csrf import csrf_exempt


def get_first_three_steps(serial_number):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT factory_id, stock_id, pharmacy_id
            FROM carton_custody cc
            WHERE cc.ssn = %s
            LIMIT 1
        """, [serial_number])
        return cursor.fetchone()

def get_medicine_data(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT m.name, m.effective_ingredient,mc.production_date,mc.expiry_date,mc.quantity
            FROM master_cartons mc JOIN medicines m on m.id=mc.medicine_id
            WHERE mc.serial_number = %s
            LIMIT 1
        """, [id])
        return cursor.fetchone()


def get_factory_data(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT f.name, f.governorate
            FROM factories f
            WHERE f.id = %s
            LIMIT 1
        """, [id])
        return cursor.fetchone()

def get_stock_data(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT s.name, s.governorate
            FROM stocks s
            WHERE s.id=%s
            LIMIT 1
        """, [id])
        return cursor.fetchone()

def get_pharmacy_data(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT p.name, p.governorate
            FROM pharmacies p
            WHERE p.id=%s
            LIMIT 1
        """, [id])
        return cursor.fetchone()

def get_patients_data(serial_number):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT p.name,p.ssn
            FROM patients p JOIN carton_patients cp ON cp.patient_id = p.id
            WHERE cp.ssn = %s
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
            ids=get_first_three_steps(serial_number)
            if not ids:
                return JsonResponse({"error": "Serial number not found in custody records"}, status=404)

            medicine_row=get_medicine_data(serial_number)
            

            factory_row = get_factory_data(ids[0])
            
            if ids[1]!=None:
                stock_row = get_stock_data(ids[1])
            else:
                stock_row=None
            if ids[2]!=None:    
                pharmacy_row = get_pharmacy_data(ids[2])
            else:
                pharmacy_row=None
            patient_names = get_patients_data(serial_number)

            if not factory_row:
                return JsonResponse({"error": "Box not found"}, status=404)

            # Build response
            response_data = {
                "medicine_name":medicine_row[0],
                "effective_ingredient":medicine_row[1],
                "number_of_packs":medicine_row[4],
                "factory": factory_row[0],
                "production_place": factory_row[1],
                "production_date": medicine_row[2].strftime('%Y-%m-%d') if medicine_row[2] else None,
                "expiry_date": medicine_row[3].strftime('%Y-%m-%d') if medicine_row[3] else None,
            }

            if stock_row:
                response_data["stock"] = stock_row[0]
                response_data["stock_place"] = stock_row[1] if stock_row[1] else None

            if pharmacy_row:
                response_data["pharmacy"] = pharmacy_row[0]
                response_data["pharmacy_place"] = pharmacy_row[1] if pharmacy_row[1] else None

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