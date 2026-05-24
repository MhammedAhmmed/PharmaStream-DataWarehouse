"""
serializers.py — Medical Fraud Detection Service
"""

from rest_framework import serializers
from .models import (
    FlaggedEvent, EventFlag,
    MasterCarton, StockOrder, FactoryTransfer, FactoryTransferCarton,
    PharmacyOrder, StockTransfer, StockTransferCarton,
    Prescription, DispensingEvent, DispensingEventCarton,
    Factory, Stock, Pharmacy, Patient, Physician, Medicine,
)


# ── Event Flag ────────────────────────────────────────────────

class EventFlagSerializer(serializers.ModelSerializer):
    class Meta:
        model  = EventFlag
        fields = ['id', 'rule_id', 'severity', 'evidence']


# ── Flagged Event List (summary) ──────────────────────────────

class FlaggedEventListSerializer(serializers.ModelSerializer):
    flags = EventFlagSerializer(many=True, read_only=True)

    class Meta:
        model  = FlaggedEvent
        fields = [
            'id', 'stream_type', 'stream_id',
            'fraud_score', 'max_severity', 'status',
            'reviewed_by', 'reviewed_at',
            'created_at', 'flags',
        ]


# ── Stream detail serializers (one per stream table) ──────────

class FactoryBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model  = Factory
        fields = ['id', 'name', 'governorate', 'region']

class StockBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model  = Stock
        fields = ['id', 'name', 'governorate', 'region']

class PharmacyBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model  = Pharmacy
        fields = ['id', 'name', 'governorate', 'region']

class PatientBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model  = Patient
        fields = ['id', 'ssn', 'name', 'governorate', 'region']

class PhysicianBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model  = Physician
        fields = ['id', 'ssn', 'name', 'governorate', 'region']

class MedicineBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model  = Medicine
        fields = ['id', 'name', 'effective_ingredient',
                  'max_number_per_patient', 'max_number_per_stock', 'max_number_per_pharmacy']


class MasterCartonDetailSerializer(serializers.ModelSerializer):
    medicine = MedicineBriefSerializer(read_only=True)
    factory  = FactoryBriefSerializer(read_only=True)

    class Meta:
        model  = MasterCarton
        fields = ['id', 'serial_number', 'medicine', 'factory',
                  'production_date', 'expiry_date', 'quantity', 'current_holder']


class StockOrderDetailSerializer(serializers.ModelSerializer):
    stock    = StockBriefSerializer(read_only=True)
    factory  = FactoryBriefSerializer(read_only=True)
    medicine = MedicineBriefSerializer(read_only=True)

    class Meta:
        model  = StockOrder
        fields = ['id', 'order_id', 'stock', 'factory', 'medicine', 'quantity', 'order_date']


class FactoryTransferCartonSerializer(serializers.ModelSerializer):
    serial_number = serializers.CharField(source='carton.serial_number')

    class Meta:
        model  = FactoryTransferCarton
        fields = ['serial_number']


class FactoryTransferDetailSerializer(serializers.ModelSerializer):
    transferred_cartons = FactoryTransferCartonSerializer(
        source='factorytransfercarton_set', many=True, read_only=True
    )

    class Meta:
        model  = FactoryTransfer
        fields = ['id', 'order_id', 'quantity', 'transfer_date', 'transferred_cartons']


class PharmacyOrderDetailSerializer(serializers.ModelSerializer):
    pharmacy = PharmacyBriefSerializer(read_only=True)
    stock    = StockBriefSerializer(read_only=True)
    medicine = MedicineBriefSerializer(read_only=True)

    class Meta:
        model  = PharmacyOrder
        fields = ['id', 'order_id', 'pharmacy', 'stock', 'medicine', 'quantity', 'order_date']


class StockTransferCartonSerializer(serializers.ModelSerializer):
    serial_number = serializers.CharField(source='carton.serial_number')

    class Meta:
        model  = StockTransferCarton
        fields = ['serial_number']


class StockTransferDetailSerializer(serializers.ModelSerializer):
    transferred_cartons = StockTransferCartonSerializer(
        source='stocktransfercarton_set', many=True, read_only=True
    )

    class Meta:
        model  = StockTransfer
        fields = ['id', 'order_id', 'quantity', 'transfer_date', 'transferred_cartons']


class PrescriptionDetailSerializer(serializers.ModelSerializer):
    patient   = PatientBriefSerializer(read_only=True)
    physician = PhysicianBriefSerializer(read_only=True)
    medicine  = MedicineBriefSerializer(read_only=True)

    class Meta:
        model  = Prescription
        fields = ['id', 'prescription_id', 'creation_date', 'expiry_date',
                  'status', 'patient', 'physician', 'medicine', 'frequency']


class DispensingEventCartonSerializer(serializers.ModelSerializer):
    serial_number = serializers.CharField(source='carton.serial_number')

    class Meta:
        model  = DispensingEventCarton
        fields = ['serial_number']


class DispensingEventDetailSerializer(serializers.ModelSerializer):
    pharmacy     = PharmacyBriefSerializer(read_only=True)
    prescription = PrescriptionDetailSerializer(read_only=True)
    patient      = PatientBriefSerializer(read_only=True)
    medicine     = MedicineBriefSerializer(read_only=True)
    dispensed_cartons = DispensingEventCartonSerializer(
        source='dispensingeventcarton_set', many=True, read_only=True
    )

    class Meta:
        model  = DispensingEvent
        fields = ['id', 'pharmacy', 'prescription', 'patient',
                  'medicine', 'frequency', 'status', 'dispensed_cartons']


# ── Flagged Event Detail ──────────────────────────────────────

class FlaggedEventDetailSerializer(serializers.ModelSerializer):
    flags        = EventFlagSerializer(many=True, read_only=True)
    stream_event = serializers.SerializerMethodField()

    class Meta:
        model  = FlaggedEvent
        fields = [
            'id', 'stream_type', 'stream_id',
            'fraud_score', 'max_severity', 'status',
            'reviewed_by', 'reviewed_at', 'notes',
            'created_at', 'flags', 'stream_event',
        ]

    # Maps stream_type → (Model, Serializer, select_related fields)
    _STREAM_MAP = {
        'medicine_production': (MasterCarton,    MasterCartonDetailSerializer,
                                ['medicine', 'factory']),
        'stock_order':         (StockOrder,       StockOrderDetailSerializer,
                                ['stock', 'factory', 'medicine']),
        'factory_transfer':    (FactoryTransfer,  FactoryTransferDetailSerializer,
                                []),
        'pharmacy_order':      (PharmacyOrder,    PharmacyOrderDetailSerializer,
                                ['pharmacy', 'stock', 'medicine']),
        'stock_transfer':      (StockTransfer,    StockTransferDetailSerializer,
                                []),
        'prescription':        (Prescription,     PrescriptionDetailSerializer,
                                ['patient', 'physician', 'medicine']),
        'dispensing':          (DispensingEvent,  DispensingEventDetailSerializer,
                                ['pharmacy', 'prescription', 'patient', 'medicine']),
    }

    def get_stream_event(self, obj: FlaggedEvent):
        entry = self._STREAM_MAP.get(obj.stream_type)
        if not entry:
            return None
        model, serializer_class, related = entry
        try:
            qs = model.objects.select_related(*related) if related else model.objects
            instance = qs.get(pk=obj.stream_id)
            return serializer_class(instance, context=self.context).data
        except model.DoesNotExist:
            return None