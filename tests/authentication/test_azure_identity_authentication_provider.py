import pytest
from azure.core.credentials import AccessToken
from azure.identity import EnvironmentCredential
from kiota_abstractions.authentication import AuthenticationProvider
from kiota_abstractions.method import Method
from kiota_abstractions.request_information import RequestInformation

from msgraph_core import NationalClouds
from msgraph_core.authentication import AzureIdentityAuthenticationProvider


class StubCredential:
    """Credential that hands out a fixed token without any network access."""

    def get_token(self, *scopes, **kwargs):
        return AccessToken("stub-token", 9999999999)


def test_subclassing():
    assert issubclass(AzureIdentityAuthenticationProvider, AuthenticationProvider)


def test_default_allowed_hosts_are_the_national_cloud_hosts():
    provider = AzureIdentityAuthenticationProvider(EnvironmentCredential())
    validator = provider.access_token_provider.get_allowed_hosts_validator()

    assert sorted(validator.get_allowed_hosts()) == [
        'dod-graph.microsoft.us',
        'graph.microsoft.com',
        'graph.microsoft.de',
        'graph.microsoft.us',
        'microsoftgraph.chinacloudapi.cn',
    ]


@pytest.mark.parametrize("cloud", list(NationalClouds))
def test_default_allowed_hosts_accept_every_national_cloud(cloud):
    provider = AzureIdentityAuthenticationProvider(EnvironmentCredential())
    validator = provider.access_token_provider.get_allowed_hosts_validator()

    assert validator.is_url_host_valid(f"{cloud.value}/v1.0/me")


def test_default_allowed_hosts_reject_other_hosts():
    provider = AzureIdentityAuthenticationProvider(EnvironmentCredential())
    validator = provider.access_token_provider.get_allowed_hosts_validator()

    assert not validator.is_url_host_valid("https://example.com/v1.0/me")


def test_explicit_allowed_hosts_are_still_used():
    provider = AzureIdentityAuthenticationProvider(
        EnvironmentCredential(), allowed_hosts=['graph.microsoft.com']
    )
    validator = provider.access_token_provider.get_allowed_hosts_validator()

    assert validator.get_allowed_hosts() == ['graph.microsoft.com']


@pytest.mark.asyncio
@pytest.mark.parametrize("cloud", list(NationalClouds))
async def test_authenticate_request_adds_token_for_every_national_cloud(cloud):
    provider = AzureIdentityAuthenticationProvider(StubCredential())
    request = RequestInformation(Method.GET, f"{cloud.value}/v1.0/me")

    await provider.authenticate_request(request)

    assert request.headers.get("Authorization") == {"Bearer stub-token"}
