import uuid

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("core", "10011_automatic_accounting_period_opening_8148"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="StandardWeeklyPayrollBatch",
            fields=[
                ("id", models.UUIDField(
                    primary_key=True,
                    default=uuid.uuid4,
                    editable=False,
                    serialize=False,
                )),
                ("period_start", models.DateField()),
                ("period_end", models.DateField(unique=True)),
                ("inventory", models.JSONField()),
                ("inventory_digest", models.CharField(max_length=64)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("created_by", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    to=settings.AUTH_USER_MODEL,
                )),
            ],
        ),
        migrations.CreateModel(
            name="StandardWeeklyPayrollClaim",
            fields=[
                ("id", models.BigAutoField(
                    primary_key=True,
                    auto_created=True,
                    serialize=False,
                    verbose_name="ID",
                )),
                ("source_digest", models.CharField(max_length=64)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("batch", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="project_claims",
                    to="core.standardweeklypayrollbatch",
                )),
                ("project", models.OneToOneField(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="standard_weekly_payroll_claim",
                    to="core.project",
                )),
            ],
        ),
        migrations.CreateModel(
            name="StandardWeeklyPayrollEvent",
            fields=[
                ("id", models.BigAutoField(
                    primary_key=True,
                    auto_created=True,
                    serialize=False,
                    verbose_name="ID",
                )),
                ("sequence", models.PositiveIntegerField()),
                ("kind", models.CharField(max_length=32)),
                ("data", models.JSONField()),
                ("digest", models.CharField(max_length=64)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("batch", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="events",
                    to="core.standardweeklypayrollbatch",
                )),
                ("created_by", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    to=settings.AUTH_USER_MODEL,
                )),
            ],
            options={
                "ordering": ["sequence"],
                "constraints": [
                    models.UniqueConstraint(
                        fields=["batch", "sequence"],
                        name="unique_standard_weekly_event_sequence",
                    ),
                ],
            },
        ),
    ]
