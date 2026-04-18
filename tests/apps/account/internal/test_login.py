from unittest.mock import Mock, patch, create_autospec

import pytest
from django.http import HttpResponse

from allauth.account.app_settings import LoginMethod
from allauth.account.internal.flows.login import derive_login_method, resume_login
from allauth.account.models import Login
from allauth.core.exceptions import ImmediateHttpResponse
from allauth.headless.internal.restkit.response import APIResponse


class TestResumeLoginImmediateHttpResponse:
    def test_headless_disabled_returns_response_directly(self, rf, user):
        request = rf.get("/")
        login = Login(user=user)
        response = HttpResponse("test response")

        with patch("allauth.account.stages.LoginStageController") as mock_ctrl_class:
            mock_ctrl = Mock()
            mock_ctrl.handle.side_effect = ImmediateHttpResponse(response)
            mock_ctrl_class.return_value = mock_ctrl

            with patch("allauth.account.internal.flows.login.allauth_settings") as mock_settings:
                mock_settings.HEADLESS_ENABLED = False
                result = resume_login(request, login)

            assert result is response

    def test_headless_enabled_non_api_response_returns_response_directly(self, rf, user):
        request = rf.get("/")
        login = Login(user=user)
        response = HttpResponse("test response")

        with patch("allauth.account.stages.LoginStageController") as mock_ctrl_class:
            mock_ctrl = Mock()
            mock_ctrl.handle.side_effect = ImmediateHttpResponse(response)
            mock_ctrl_class.return_value = mock_ctrl

            with patch("allauth.account.internal.flows.login.allauth_settings") as mock_settings:
                mock_settings.HEADLESS_ENABLED = True
                result = resume_login(request, login)

            assert result is response

    def test_headless_enabled_api_response_reraises_exception(self, rf, user):
        request = rf.get("/")
        login = Login(user=user)
        api_response = create_autospec(APIResponse, instance=True)

        with patch("allauth.account.stages.LoginStageController") as mock_ctrl_class:
            mock_ctrl = Mock()
            mock_ctrl.handle.side_effect = ImmediateHttpResponse(api_response)
            mock_ctrl_class.return_value = mock_ctrl

            with patch("allauth.account.internal.flows.login.allauth_settings") as mock_settings:
                mock_settings.HEADLESS_ENABLED = True
                with pytest.raises(ImmediateHttpResponse) as exc_info:
                    resume_login(request, login)

            assert exc_info.value.response is api_response


class TestDeriveLoginMethod:
    def test_single_login_method_returns_that_method(self, settings):
        settings.ACCOUNT_LOGIN_METHODS = ["username"]
        result = derive_login_method("any_input")
        assert result == LoginMethod.USERNAME

    def test_email_input_with_email_method_returns_email(self, settings):
        settings.ACCOUNT_LOGIN_METHODS = ["email", "username"]
        result = derive_login_method("test@example.com")
        assert result == LoginMethod.EMAIL

    def test_non_email_input_with_email_method_falls_through(self, settings):
        settings.ACCOUNT_LOGIN_METHODS = ["email", "username"]
        result = derive_login_method("notanemail")
        assert result == LoginMethod.USERNAME

    def test_phone_input_with_phone_method_returns_phone(self, settings):
        settings.ACCOUNT_LOGIN_METHODS = ["phone", "username"]
        with patch("allauth.account.internal.flows.login.get_adapter") as mock_get_adapter:
            mock_adapter = Mock()
            mock_phone_field = Mock()
            mock_phone_field.clean.return_value = "+31123456789"
            mock_adapter.phone_form_field.return_value = mock_phone_field
            mock_get_adapter.return_value = mock_adapter

            result = derive_login_method("+31123456789")

        assert result == LoginMethod.PHONE

    def test_non_phone_input_with_phone_method_falls_through(self, settings):
        settings.ACCOUNT_LOGIN_METHODS = ["phone", "username"]
        with patch("allauth.account.internal.flows.login.get_adapter") as mock_get_adapter:
            from django.core.exceptions import ValidationError

            mock_adapter = Mock()
            mock_phone_field = Mock()
            mock_phone_field.clean.side_effect = ValidationError("invalid phone")
            mock_adapter.phone_form_field.return_value = mock_phone_field
            mock_get_adapter.return_value = mock_adapter

            result = derive_login_method("invalid")

        assert result == LoginMethod.USERNAME

    def test_email_phone_username_methods_prioritize_email_then_phone_then_username(
        self, settings
    ):
        settings.ACCOUNT_LOGIN_METHODS = ["email", "phone", "username"]

        result = derive_login_method("user@example.com")
        assert result == LoginMethod.EMAIL

    def test_email_phone_username_methods_phone_when_email_fails(self, settings):
        settings.ACCOUNT_LOGIN_METHODS = ["email", "phone", "username"]

        with patch("allauth.account.internal.flows.login.get_adapter") as mock_get_adapter:
            mock_adapter = Mock()
            mock_phone_field = Mock()
            mock_phone_field.clean.return_value = "+31123456789"
            mock_adapter.phone_form_field.return_value = mock_phone_field
            mock_get_adapter.return_value = mock_adapter

            result = derive_login_method("+31123456789")

        assert result == LoginMethod.PHONE

    def test_email_phone_username_methods_username_when_all_else_fails(self, settings):
        settings.ACCOUNT_LOGIN_METHODS = ["email", "phone", "username"]

        with patch("allauth.account.internal.flows.login.get_adapter") as mock_get_adapter:
            from django.core.exceptions import ValidationError

            mock_adapter = Mock()
            mock_phone_field = Mock()
            mock_phone_field.clean.side_effect = ValidationError("invalid phone")
            mock_adapter.phone_form_field.return_value = mock_phone_field
            mock_get_adapter.return_value = mock_adapter

            result = derive_login_method("myusername123")

        assert result == LoginMethod.USERNAME
