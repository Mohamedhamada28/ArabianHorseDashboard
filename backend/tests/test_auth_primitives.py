from app.auth.passwords import hash_password, verify_password
from app.auth.tokens import (
    create_access_token,
    decode_access_token,
    hash_refresh_token,
    new_refresh_token,
)


def test_password_hash_is_not_the_password_and_verifies():
    encoded = hash_password("correct horse battery staple")

    assert encoded != "correct horse battery staple"
    assert verify_password("correct horse battery staple", encoded)
    assert not verify_password("wrong password", encoded)


def test_access_tokens_are_signed_and_typed():
    token = create_access_token("user-123", token_version=2, secret="s" * 64, issuer="test-api", lifetime_seconds=120)
    claims = decode_access_token(token, secret="s" * 64, issuer="test-api")

    assert claims["sub"] == "user-123"
    assert claims["typ"] == "access"
    assert claims["ver"] == 2


def test_refresh_token_storage_uses_a_digest():
    token = new_refresh_token()
    digest = hash_refresh_token(token)

    assert token != digest
    assert len(digest) == 64
    assert digest == hash_refresh_token(token)
