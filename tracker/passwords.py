"""Account password bounds without strength/composition rules."""
from django.core.exceptions import ValidationError


class AccountPasswordValidator:
    def validate(self, password, user=None):
        if not isinstance(password, str) or not password.strip():
            raise ValidationError('Enter a nonempty password.', code='password_empty')
        if len(password) > 256:
            raise ValidationError('Use at most 256 characters.', code='password_too_long')

    def get_help_text(self):
        return 'Enter a nonempty password of up to 256 characters. Numbers are allowed; no minimum length or character mix is required.'
