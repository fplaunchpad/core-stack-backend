from django.apps import AppConfig


class PublicApiConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'public_api'


from django.core.checks import Error, register  # noqa: E402


@register()
def _trial_check_e1(app_configs, **kwargs):
    return [Error("trial error one", id="trial.E001")]


@register()
def _trial_check_e2(app_configs, **kwargs):
    return [Error("trial error two", id="trial.E002")]
