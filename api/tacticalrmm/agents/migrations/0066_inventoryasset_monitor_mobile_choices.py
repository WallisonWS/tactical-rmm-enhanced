# Generated cleanly for monitor and celular_mobile inventory categories

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("agents", "0065_inventoryasset"),
    ]

    operations = [
        migrations.AlterField(
            model_name="inventoryasset",
            name="category",
            field=models.CharField(
                choices=[
                    ("ativo_monitorado", "Ativo Monitorado (Com Agente)"),
                    ("monitor", "Monitor / Tela"),
                    ("celular_mobile", "Celular / Tablet Corporativo"),
                    ("ativo_rede", "Ativo de Rede (Switch / Roteador / AP / Firewall)"),
                    ("passivo_rede", "Passivo de Rede (Patch Panel / Rack / Cabo / Tomada)"),
                    ("estacao_sem_agente", "Computador / Servidor (Sem Agente)"),
                    ("equipamento_medico", "Equipamento Médico / Diagnose"),
                    ("impressora_periferico", "Impressora / Scanner / CFTV / Periférico"),
                ],
                db_index=True,
                default="ativo_rede",
                max_length=40,
            ),
        ),
    ]
