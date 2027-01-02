import pytest
from azure.identity import EnvironmentCredential
from kiota_abstractions.authentication import AuthenticationProvider

from msgraph_core import NationalClouds
from msgraph_core.authentication import AzureIdentityAuthenticationProvider


def test_subclassing():
    assert issubclass(AzureIdentityAuthenticationProvider, AuthenticationProvider)


@pytest.mark.parametrize("cloud", list(NationalClouds))
def test_default_allowed_hosts_include_national_clouds(cloud):
    provider = AzureIdentityAuthenticationProvider(EnvironmentCredential())
    validator = provider.access_token_provider.get_allowed_hosts_validator()

    assert validator.is_url_host_valid(f"{cloud.value}/v1.0/me")


def test_default_allowed_hosts_exclude_other_hosts():
    provider = AzureIdentityAuthenticationProvider(EnvironmentCredential())
    validator = provider.access_token_provider.get_allowed_hosts_validator()

    assert not validator.is_url_host_valid("https://example.com/v1.0/me")
