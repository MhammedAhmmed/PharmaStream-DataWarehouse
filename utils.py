import base64
import csv
import json

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding

def read_json_file(file_path):
  with open(file_path, mode= 'r') as json_file:
    return json.load(json_file)

def read_csv_file(file_path):
    data = []
    with open(file_path, mode='r') as csv_file:
        reader = csv.DictReader(csv_file)
        for row in reader:
            data.append(row)
    return data

# def sign(private_key_pem, data):
#   # Load the private key
#   # 1. Clean the string if it has the b'...' wrapper
#   clean_pem = private_key_pem
#   if clean_pem.startswith("b'") or clean_pem.startswith('b"'):
#       clean_pem = clean_pem[2:-1]  # Remove the b' at the start and ' at the end

#   # 2. Convert escaped newlines back to actual newlines
#   clean_pem = clean_pem.replace("\\n", "\n")

#   # 3. Convert to bytes
#   private_key_bytes = clean_pem.encode('utf-8')

#   private_key = serialization.load_pem_private_key(
#       private_key_bytes,
#       password=None
#   )

#   # Sign the data
#   signature = private_key.sign(
#       data,
#       padding.PSS(
#           mgf=padding.MGF1(hashes.SHA256()),
#           salt_length=padding.PSS.MAX_LENGTH
#       ),
#       hashes.SHA256()
#   )
#   return base64.b64encode(signature).decode('utf-8')

# def sign(private_key_pem: str, data: dict) -> str:
#     # 1. Clean the string if it has the b'...' wrapper
#     clean_pem = private_key_pem
#     if clean_pem.startswith("b'") or clean_pem.startswith('b"'):
#         clean_pem = clean_pem[2:-1]

#     # 2. Convert escaped newlines back to actual newlines
#     clean_pem = clean_pem.replace("\\n", "\n")
#     private_key_bytes = clean_pem.encode('utf-8')

#     # 3. Load the key
#     private_key = serialization.load_pem_private_key(
#         private_key_bytes,
#         password=None
#     )

#     # 4. Serialize the dictionary deterministically (no field filtering)
#     payload_bytes = json.dumps(
#         data, 
#         sort_keys=True, 
#         separators=(",", ":")
#     ).encode('utf-8')

#     # 5. Sign the bytes
#     signature = private_key.sign(
#         payload_bytes,
#         padding.PSS(
#             mgf=padding.MGF1(hashes.SHA256()),
#             salt_length=padding.PSS.MAX_LENGTH
#         ),
#         hashes.SHA256()
#     )
    
#     return base64.b64encode(signature).decode('utf-8')

class BytesEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, bytes):
            return obj.decode('utf-8')
        return super().default(obj)

_KEY_CACHE = {}

def sign(private_key_pem: str, data) -> str:
    global _KEY_CACHE
    
    # 1. Clean the string if it has the b'...' wrapper
    clean_pem = private_key_pem
    if clean_pem.startswith("b'") or clean_pem.startswith('b"'):
        clean_pem = clean_pem[2:-1]

    # 2. Convert escaped newlines back to actual newlines
    clean_pem = clean_pem.replace("\\n", "\n")
    
    if clean_pem in _KEY_CACHE:
        private_key = _KEY_CACHE[clean_pem]
    else:
        private_key_bytes = clean_pem.encode('utf-8')
        # 3. Load the key
        private_key = serialization.load_pem_private_key(
            private_key_bytes,
            password=None
        )
        _KEY_CACHE[clean_pem] = private_key

    # 4. Ensure data is a dictionary (in case a byte-string or JSON string was passed)
    if isinstance(data, bytes):
        data = json.loads(data.decode('utf-8'))
    elif isinstance(data, str):
        data = json.loads(data)

    # 5. Serialize the dictionary deterministically
    # Using cls=BytesEncoder prevents the TypeError if the dictionary contains byte values
    payload_bytes = json.dumps(
        data, 
        sort_keys=True, 
        separators=(",", ":"),
        cls=BytesEncoder
    ).encode('utf-8')

    # 6. Sign the bytes
    signature = private_key.sign(
        payload_bytes,
        padding.PSS(
            mgf=padding.MGF1(hashes.SHA256()),
            # salt_length=padding.PSS.MAX_LENGTH
            salt_length=32
        ),
        hashes.SHA256()
    )
    
    return base64.b64encode(signature).decode('utf-8')

def verify(public_key_pem, data, signature):
  public_key = serialization.load_pem_public_key(public_key_pem)

  try:
      public_key.verify(
          signature,
          data.encode(),
          padding.PSS(
              mgf=padding.MGF1(hashes.SHA256()),
              salt_length=padding.PSS.MAX_LENGTH
          ),
          hashes.SHA256()
      )
      return True
  except Exception:
      return False

def delivery_report(err, msg):
    if err:
        print(f"Message delivery failed: {err}")

def encode(msg):
    return json.dumps(msg).encode('utf-8')

def decode(msg):
    decoded_msg = msg.value().decode('utf-8')
    return json.loads(decoded_msg)