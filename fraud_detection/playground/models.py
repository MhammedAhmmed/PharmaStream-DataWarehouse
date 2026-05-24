from django.db import models


class Factory(models.Model):
    name = models.CharField(max_length=255, unique=True)
    governorate = models.CharField(max_length=100)
    region = models.CharField(max_length=100)

    class Meta:
        db_table = 'factories'
        verbose_name_plural = 'factories'

    def __str__(self):
        return self.name


class Stock(models.Model):
    name = models.CharField(max_length=255, unique=True)
    governorate = models.CharField(max_length=100)
    region = models.CharField(max_length=100)

    class Meta:
        db_table = 'stocks'

    def __str__(self):
        return self.name


class Pharmacy(models.Model):
    name = models.CharField(max_length=255, unique=True)
    governorate = models.CharField(max_length=100)
    region = models.CharField(max_length=100)

    class Meta:
        db_table = 'pharmacies'
        verbose_name_plural = 'pharmacies'

    def __str__(self):
        return self.name


class Patient(models.Model):
    ssn = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=255)
    governorate = models.CharField(max_length=100)
    region = models.CharField(max_length=100)

    class Meta:
        db_table = 'patients'

    def __str__(self):
        return self.name


class Physician(models.Model):
    ssn = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=255)
    governorate = models.CharField(max_length=100)
    region = models.CharField(max_length=100)

    class Meta:
        db_table = 'physicians'

    def __str__(self):
        return self.name


class Medicine(models.Model):
    name = models.CharField(max_length=255, unique=True)
    effective_ingredient = models.CharField(max_length=255)
    description_and_primary_usage = models.TextField(blank=True, null=True)
    max_number_per_patient = models.PositiveSmallIntegerField()
    max_number_per_stock = models.PositiveIntegerField()
    max_number_per_pharmacy = models.PositiveSmallIntegerField()

    class Meta:
        db_table = 'medicines'

    def __str__(self):
        return self.name

class MedicineTargetDisease(models.Model):
    medicine = models.ForeignKey(Medicine, on_delete=models.CASCADE, related_name='target_diseases', db_column='medicine_id')
    disease = models.CharField(max_length=255)

    class Meta:
        db_table = 'medicine_target_diseases'
        unique_together = [('medicine', 'disease')]

    def __str__(self):
        return f'{self.medicine.name} {self.disease}'


class MasterCarton(models.Model):
    class Holder(models.TextChoices):
        FACTORY = 'FACTORY'
        STOCK = 'STOCK',
        PHARMACY = 'PHARMACY',
        DISPENSED = 'DISPENSED'

    serial_number = models.CharField(max_length=255, unique=True)
    medicine = models.ForeignKey(Medicine, on_delete=models.PROTECT, related_name='cartons', db_column='medicine_id')
    factory = models.ForeignKey(Factory, on_delete=models.PROTECT, related_name='cartons', db_column='factory_id')
    production_date = models.DateField()
    expiry_date = models.DateField()
    quantity = models.PositiveIntegerField()
    current_holder = models.CharField(max_length=10, default=Holder.FACTORY, choices=Holder)

    class Meta:
        db_table = 'master_cartons'
        indexes = [
            models.Index(fields=['medicine'], name='idx_mc_medicine'),
            models.Index(fields=['factory'], name='idx_mc_factory'),
            models.Index(fields=['current_holder'], name='idx_mc_holder'),
            models.Index(fields=['expiry_date'], name='idx_mc_expiry'),
        ]

    def __str__(self):
        return self.serial_number


class StockOrder(models.Model):
    order_id = models.CharField(max_length=100, unique=True)
    stock = models.ForeignKey(Stock, on_delete=models.PROTECT,
                              db_column='stock_id', related_name='stock_orders')
    factory = models.ForeignKey(Factory, on_delete=models.PROTECT,
                                db_column='factory_id', related_name='stock_orders')
    medicine = models.ForeignKey(Medicine, on_delete=models.PROTECT,
                                 db_column='medicine_id', related_name='stock_orders')
    quantity = models.PositiveIntegerField()
    order_date = models.DateField()

    class Meta:
        db_table = 'stock_orders'
        indexes = [
            models.Index(fields=['stock'], name='idx_so_stock'),
            models.Index(fields=['factory'], name='idx_so_factory'),
            models.Index(fields=['medicine'], name='idx_so_medicine'),
            models.Index(fields=['order_id'], name='idx_so_order_id'),
        ]

    def __str__(self):
        return self.order_id


class FactoryTransfer(models.Model):
    order_id = models.CharField(max_length=100)
    quantity = models.PositiveIntegerField()
    transfer_date = models.DateField()
    cartons = models.ManyToManyField(MasterCarton,
                                     through='FactoryTransferCarton',
                                     related_name='factory_transfers')

    class Meta:
        db_table = 'factory_transfers'
        indexes = [models.Index(fields=['order_id'], name='idx_ft_order')]

    def __str__(self):
        return f'FactoryTransfer #{self.id} order={self.order_id}'


class FactoryTransferCarton(models.Model):
    transfer = models.ForeignKey(FactoryTransfer, on_delete=models.CASCADE,
                                 db_column='transfer_id', primary_key=True)
    carton = models.ForeignKey(MasterCarton, on_delete=models.CASCADE,
                               db_column='carton_id')

    class Meta:
        db_table = 'factory_transfer_cartons'
        unique_together = [('transfer', 'carton')]


class PharmacyOrder(models.Model):
    order_id = models.CharField(max_length=100, unique=True)
    pharmacy = models.ForeignKey(Pharmacy, on_delete=models.PROTECT,
                                 db_column='pharmacy_id', related_name='pharmacy_orders')
    stock = models.ForeignKey(Stock, on_delete=models.PROTECT,
                              db_column='stock_id', related_name='pharmacy_orders')
    medicine = models.ForeignKey(Medicine, on_delete=models.PROTECT,
                                 db_column='medicine_id', related_name='pharmacy_orders')
    quantity = models.PositiveIntegerField()
    order_date = models.DateField()

    class Meta:
        db_table = 'pharmacy_orders'
        indexes = [
            models.Index(fields=['pharmacy'], name='idx_po_pharmacy'),
            models.Index(fields=['stock'], name='idx_po_stock'),
            models.Index(fields=['medicine'], name='idx_po_medicine'),
            models.Index(fields=['order_id'], name='idx_po_order_id'),
        ]

    def __str__(self):
        return self.order_id


class StockTransfer(models.Model):
    order_id = models.CharField(max_length=100)
    quantity = models.PositiveIntegerField()
    transfer_date = models.DateField()
    cartons = models.ManyToManyField(MasterCarton,
                                     through='StockTransferCarton',
                                     related_name='stock_transfers')

    class Meta:
        db_table = 'stock_transfers'
        indexes = [models.Index(fields=['order_id'], name='idx_st_order')]

    def __str__(self):
        return f'StockTransfer #{self.id} order={self.order_id}'


class StockTransferCarton(models.Model):
    transfer = models.ForeignKey(StockTransfer, on_delete=models.CASCADE,
                                 db_column='transfer_id', primary_key=True)
    carton = models.ForeignKey(MasterCarton, on_delete=models.CASCADE,
                               db_column='carton_id')

    class Meta:
        db_table = 'stock_transfer_cartons'
        unique_together = [('transfer', 'carton')]


class Prescription(models.Model):
    class Status(models.TextChoices):
        NOT_DISPENSED = 'Not Dispensed',
        DISPENSED = 'Dispensed'


    prescription_id = models.CharField(max_length=100, unique=True)
    creation_date = models.DateField()
    expiry_date = models.DateField()
    status = models.CharField(max_length=20, choices=Status,
                              default='NOT-DISPENSED')
    patient = models.ForeignKey(Patient, on_delete=models.PROTECT,
                                db_column='patient_id', related_name='prescriptions')
    physician = models.ForeignKey(Physician, on_delete=models.PROTECT,
                                  db_column='physician_id', related_name='prescriptions')
    medicine = models.ForeignKey(Medicine, on_delete=models.PROTECT,
                                 db_column='medicine_id', related_name='prescriptions')
    frequency = models.PositiveSmallIntegerField()

    class Meta:
        db_table = 'prescriptions'
        indexes = [
            models.Index(fields=['patient'], name='idx_rx_patient'),
            models.Index(fields=['physician'], name='idx_rx_physician'),
            models.Index(fields=['medicine'], name='idx_rx_medicine'),
            models.Index(fields=['status'], name='idx_rx_status'),
            models.Index(fields=['expiry_date'], name='idx_rx_expiry'),
        ]

    def __str__(self):
        return self.prescription_id


class DispensingEvent(models.Model):
    Status = {
        'PARTIALLY-DISPENSED' : 'Partially Dispensed',
        'DISPENSED' : 'Dispensed'
    }

    pharmacy = models.ForeignKey(Pharmacy, on_delete=models.PROTECT,
                                 db_column='pharmacy_id', related_name='dispensing_events')
    prescription = models.ForeignKey(Prescription, on_delete=models.PROTECT,
                                     db_column='prescription_id', related_name='dispensing_events')
    patient = models.ForeignKey(Patient, on_delete=models.PROTECT,
                                db_column='patient_id', related_name='dispensing_events')
    medicine = models.ForeignKey(Medicine, on_delete=models.PROTECT,
                                 db_column='medicine_id', related_name='dispensing_events')
    frequency = models.PositiveSmallIntegerField()
    status = models.CharField(max_length=25, choices=Status)
    cartons = models.ManyToManyField(MasterCarton,
                                     through='DispensingEventCarton',
                                     related_name='dispensing_events')

    class Meta:
        db_table = 'dispensing_events'
        indexes = [
            models.Index(fields=['pharmacy'], name='idx_de_pharmacy'),
            models.Index(fields=['prescription'], name='idx_de_prescription'),
            models.Index(fields=['patient'], name='idx_de_patient'),
            models.Index(fields=['medicine'], name='idx_de_medicine'),
        ]


class DispensingEventCarton(models.Model):
    dispensing = models.ForeignKey(DispensingEvent, on_delete=models.CASCADE,
                                   db_column='dispensing_id', primary_key=True)
    carton = models.ForeignKey(MasterCarton, on_delete=models.CASCADE,
                               db_column='carton_id')

    class Meta:
        db_table = 'dispensing_event_cartons'
        unique_together = [('dispensing', 'carton')]


# ============================================================
# SECTION 3: CUSTODY & PATIENT TRACKING
# ============================================================

class CartonCustody(models.Model):
    ssn = models.CharField(max_length=255, unique=True)
    factory = models.ForeignKey(Factory, on_delete=models.PROTECT,
                                db_column='factory_id', related_name='custody_records')
    stock = models.ForeignKey(Stock, on_delete=models.PROTECT, null=True, blank=True,
                              db_column='stock_id', related_name='custody_records')
    pharmacy = models.ForeignKey(Pharmacy, on_delete=models.PROTECT, null=True, blank=True,
                                 db_column='pharmacy_id', related_name='custody_records')

    class Meta:
        db_table = 'carton_custody'
        verbose_name_plural = 'carton custody records'
        indexes = [
            models.Index(fields=['factory'], name='idx_cc_factory'),
            models.Index(fields=['stock'], name='idx_cc_stock'),
            models.Index(fields=['pharmacy'], name='idx_cc_pharmacy'),
        ]

    def __str__(self):
        return self.ssn


class CartonPatient(models.Model):
    ssn = models.CharField(max_length=255)
    patient = models.ForeignKey(Patient, on_delete=models.PROTECT,
                                db_column='patient_id', related_name='carton_patients')

    class Meta:
        db_table = 'carton_patients'
        unique_together = [('ssn', 'patient')]
        indexes = [models.Index(fields=['patient'], name='idx_cp_patient')]

    def __str__(self):
        return f'{self.ssn} → {self.patient.name}'


# ============================================================
# SECTION 4: FRAUD TABLES
# ============================================================

class FlaggedEvent(models.Model):
    # 1. Stream Type Choices
    class StreamType(models.TextChoices):
        MEDICINE_PRODUCTION = 'medicine_production', 'Medicine Production'
        STOCK_ORDER = 'stock_order', 'Stock Order'
        FACTORY_TRANSFER = 'factory_transfer', 'Factory Transfer'
        PHARMACY_ORDER = 'pharmacy_order', 'Pharmacy Order'
        STOCK_TRANSFER = 'stock_transfer', 'Stock Transfer'
        PRESCRIPTION = 'prescription', 'Prescription'
        DISPENSING = 'dispensing', 'Dispensing'

    # 2. Severity Choices
    class Severity(models.TextChoices):
        LOW = 'low', 'Low'
        MEDIUM = 'medium', 'Medium'
        HIGH = 'high', 'High'
        CRITICAL = 'critical', 'Critical'

    # 3. Status Choices
    class Status(models.TextChoices):
        OPEN = 'OPEN', 'Open'
        REVIEWED = 'REVIEWED', 'Reviewed'
        RESOLVED = 'RESOLVED', 'Resolved'
        FALSE_POSITIVE = 'FALSE_POSITIVE', 'False Positive'


    stream_type = models.CharField(max_length=25, choices=StreamType.choices)
    stream_id = models.PositiveIntegerField()  # soft ref — no FK
    fraud_score = models.DecimalField(max_digits=4, decimal_places=3)
    max_severity = models.CharField(max_length=10, choices=Severity.choices)
    status = models.CharField(max_length=20, choices=Status.choices,
                              default=Status.OPEN)
    reviewed_by = models.CharField(max_length=100, blank=True, null=True)
    reviewed_at = models.DateTimeField(blank=True, null=True)
    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'flagged_events'
        unique_together = [('stream_type', 'stream_id')]
        indexes = [
            models.Index(fields=['max_severity'], name='idx_fe_severity'),
            models.Index(fields=['status'], name='idx_fe_status'),
            models.Index(fields=['created_at'], name='idx_fe_created'),
            models.Index(fields=['stream_type'], name='idx_fe_type'),
        ]
        ordering = ['-created_at']

    def __str__(self):
        return f'FlaggedEvent #{self.id} [{self.max_severity}] {self.stream_type}:{self.stream_id}'


class EventFlag(models.Model):
    Severity = {
        'low': 'Low',
        'medium': 'Medium',
        'high': 'High',
        'critical': 'Critical'
    }

    flagged_event = models.ForeignKey(FlaggedEvent, on_delete=models.CASCADE,
                                      db_column='flagged_event_id', related_name='flags')
    rule_id = models.CharField(max_length=20)
    severity = models.CharField(max_length=10, choices=Severity)
    evidence = models.JSONField(blank=True, null=True)

    class Meta:
        db_table = 'event_flags'
        indexes = [
            models.Index(fields=['flagged_event'], name='idx_ef_flagged_event'),
            models.Index(fields=['rule_id'], name='idx_ef_rule'),
            models.Index(fields=['severity'], name='idx_ef_severity'),
        ]

    def __str__(self):
        return f'{self.rule_id} on FlaggedEvent #{self.flagged_event_id}'

# # Create your models here.
# class Task(models.Model):
#     title = models.CharField(max_length=200)
#     description = models.TextField()
#     is_completed = models.BooleanField(default=False)
#     created_at = models.DateTimeField(auto_now_add=True)
#
#     def __str__(self):
#         return self.title