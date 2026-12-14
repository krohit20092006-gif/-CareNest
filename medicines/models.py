from datetime import timedelta
from django.db import models


class Medicine(models.Model):
    TYPES = [("tablet", "Tablet"), ("capsule", "Capsule"), ("syrup", "Syrup"), ("injection", "Injection"),
             ("drops", "Drops"), ("other", "Other")]
    FREQ = [("daily", "Daily"), ("twice_daily", "Twice daily"), ("custom", "Custom multiple daily doses"),
            ("weekly", "Weekly schedule")]
    family = models.ForeignKey("families.Family", on_delete=models.CASCADE, related_name="medicines")
    patient = models.ForeignKey("families.FamilyMember", on_delete=models.CASCADE, related_name="medicines")
    name = models.CharField(max_length=120)
    photo = models.ImageField(upload_to="medicines/", blank=True)
    dosage = models.CharField(max_length=60)
    medicine_type = models.CharField(max_length=10, choices=TYPES, default="tablet")
    frequency = models.CharField(max_length=12, choices=FREQ, default="daily")
    times = models.CharField(max_length=120, default="09:00")      # "09:00,21:00"
    weekdays = models.CharField(max_length=20, blank=True)         # "0,2,4" (Mon=0)
    start_date = models.DateField()
    duration_days = models.PositiveIntegerField(default=30)
    end_date = models.DateField(editable=False)
    instructions = models.CharField(max_length=200, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["family", "is_active", "end_date"])]
        ordering = ["name"]

    def save(self, *args, **kwargs):
        # End Date = Start Date + Duration - 1 day
        self.end_date = self.start_date + timedelta(days=self.duration_days - 1)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} {self.dosage}"

    @property
    def time_list(self):
        return [t for t in self.times.split(",") if t]

    @property
    def weekday_list(self):
        return [int(d) for d in self.weekdays.split(",") if d != ""]

    @property
    def image_url(self):
        from django.templatetags.static import static
        if self.photo:
            return self.photo.url
        return static(f"icons/{self.medicine_type if self.medicine_type in ('tablet','capsule','syrup','injection','drops') else 'tablet'}.svg")


class ReminderLog(models.Model):
    RESP = [("pending", "Pending"), ("taken", "Taken"), ("not_taken", "Not Taken"), ("missed", "Missed")]
    medicine = models.ForeignKey(Medicine, on_delete=models.CASCADE, related_name="logs")
    patient = models.ForeignKey("families.FamilyMember", on_delete=models.CASCADE, related_name="logs")
    family = models.ForeignKey("families.Family", on_delete=models.CASCADE, related_name="logs")
    scheduled_at = models.DateTimeField(db_index=True)
    response = models.CharField(max_length=10, choices=RESP, default="pending")
    responded_at = models.DateTimeField(null=True, blank=True)
    # 0 none, 1 first, 2 second, 3 urgent third, 4 escalated to Family Head
    escalation_level = models.PositiveSmallIntegerField(default=0)
    last_reminded_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["medicine", "scheduled_at"], name="uniq_dose_per_slot")]
        indexes = [models.Index(fields=["family", "scheduled_at"]), models.Index(fields=["patient", "scheduled_at"])]
        ordering = ["scheduled_at"]
