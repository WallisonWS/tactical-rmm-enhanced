# Generated cleanly for em_manutencao and emprestado inventory categories

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("agents", "0066_inventoryasset_monitor_mobile_choices"),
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
                    ("em_manutencao", "Equipamento em Manutenção"),
                    ("emprestado", "Equipamento Emprestado"),
                ],
                db_index=True,
                default="ativo_rede",
                max_length=40,
            ),
        ),
    ]
