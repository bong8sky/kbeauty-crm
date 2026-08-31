from django.apps import AppConfig


class CustomersConfig(AppConfig):
    name = 'customers'

    def ready(self):
        import customers.models  # noqa: F401  — signals connected via @receiver in models.py
