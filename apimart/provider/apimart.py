from dify_plugin import ModelProvider
from access import check_access


class APIMartProvider(ModelProvider):
    def validate_provider_credentials(self, credentials):
        check_access(credentials)
