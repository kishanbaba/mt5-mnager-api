"""Unit tests for API key auth, IP allowlist, RBAC isolation, admin auth, and offline licensing."""

from __future__ import annotations

import base64
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from mt5_gateway.core.config_schemas import (
    ApiClientRecord,
    ClientPermissionPolicy,
    ClientsConfig,
    InterfaceAccess,
    PermissionsConfig,
    ServerScopePolicy,
)
from mt5_gateway.core.errors import AuthenticationError, AuthorizationError, LicenseError
from mt5_gateway.core.models import EventScope, GatewayEvent, UserProfile
from mt5_gateway.security.admin_auth import AdminAuthManager, compute_totp
from mt5_gateway.security.api_keys import generate_api_key
from mt5_gateway.security.auth import Authenticator, resolve_client_ip
from mt5_gateway.security.authorization import AuthorizationService
from mt5_gateway.security.licensing import (
    LicensePayload,
    LicensePolicyHooks,
    OfflineLicenseVerifier,
    canonical_license_bytes,
    read_windows_machine_guid,
)
from mt5_gateway.storage.atomic_json import AtomicJsonStore
from mt5_gateway.storage.audit_log import JsonlLogger
from mt5_gateway.storage.dpapi_secrets import DpapiSecretStore


def _setup_auth_env(tmp_path: Path):
    store = AtomicJsonStore()
    audit = JsonlLogger(tmp_path / "logs", "security")
    tok_a, pref_a, hash_a = generate_api_key("client_a")
    tok_b, pref_b, hash_b = generate_api_key("client_b")

    clients = ClientsConfig(
        clients=[
            ApiClientRecord(
                client_id="client_a",
                name="Client A",
                key_prefix=pref_a,
                key_hash=hash_a,
                ip_allowlist=["127.0.0.1/32"],
            ),
            ApiClientRecord(
                client_id="client_b",
                name="Client B",
                key_prefix=pref_b,
                key_hash=hash_b,
                ip_allowlist=["10.0.0.0/8"],
            ),
        ]
    )
    perms = PermissionsConfig(
        permissions={
            "client_a": ClientPermissionPolicy(
                client_id="client_a",
                interfaces=InterfaceAccess(rest=True, websocket=True, mcp=True),
                capabilities=["users:read", "positions:read", "events:read"],
                server_scopes={
                    "srv_1": ServerScopePolicy(
                        allowed_groups=["real\\eur\\*"],
                        denied_groups=["real\\eur\\vip"],
                        allowed_logins=[1001],
                        denied_logins=[1002],
                        allowed_symbols=["EURUSD"],
                        pii_access="masked",
                    )
                },
            ),
            "client_b": ClientPermissionPolicy(
                client_id="client_b",
                interfaces=InterfaceAccess(rest=True, websocket=False, mcp=False),
                capabilities=["users:read"],
                server_scopes={"srv_2": ServerScopePolicy(allowed_groups=["demo\\*"])},
            ),
        }
    )
    c_path = tmp_path / "clients.json"
    p_path = tmp_path / "permissions.json"
    store.write_model(c_path, clients)
    store.write_model(p_path, perms)
    auth = Authenticator(c_path, p_path, store, audit, trusted_proxies=["10.99.0.1/32"])
    authz = AuthorizationService(audit)
    return auth, authz, tok_a, tok_b


def test_ip_spoof_ignored_from_untrusted_peer() -> None:
    assert resolve_client_ip("192.168.1.50", "127.0.0.1", ["10.99.0.1/32"]) == "192.168.1.50"
    assert resolve_client_ip("10.99.0.1", "203.0.113.5", ["10.99.0.1/32"]) == "203.0.113.5"


def test_deny_precedence_and_pii_masking(tmp_path: Path) -> None:
    auth, authz, tok_a, tok_b = _setup_auth_env(tmp_path)
    pa = auth.authenticate(tok_a, peer_ip="127.0.0.1")

    # Denied group overrides allowed_logins
    with pytest.raises(AuthorizationError):
        authz.assert_login_and_group_allowed(pa, "srv_1", login=1001, group="real\\eur\\vip", action="read")
    # Denied login overrides allowed_groups
    with pytest.raises(AuthorizationError):
        authz.assert_login_and_group_allowed(pa, "srv_1", login=1002, group="real\\eur\\std", action="read")
    # Allowed group works
    scope = authz.assert_login_and_group_allowed(pa, "srv_1", login=5555, group="real\\eur\\std", action="read")
    # Server B rejected
    with pytest.raises(AuthorizationError):
        authz.get_server_scope(pa, "srv_2")

    # Client B blocked from 127.0.0.1
    with pytest.raises(AuthorizationError):
        auth.authenticate(tok_b, peer_ip="127.0.0.1")

    # PII masking
    masked = authz.apply_pii_policy(
        UserProfile(
            login=5555,
            name="Alice Smith",
            first_name="Alice",
            last_name="Smith",
            group="real\\eur\\std",
            leverage=100,
            balance=1000.0,
            credit=0.0,
            email="alice@example.com",
            phone="+1234567890",
        ),
        scope,
    )
    assert masked.email == "***@example.com"
    assert masked.phone == "***7890"
    assert masked.first_name == "A***"


def test_event_revalidation_blocks_unauthorized_events(tmp_path: Path) -> None:
    auth, authz, tok_a, _ = _setup_auth_env(tmp_path)
    pa = auth.authenticate(tok_a, peer_ip="127.0.0.1")

    ev_ok = GatewayEvent(
        event_id="e1",
        server_id="srv_1",
        seq=1,
        ts_utc=datetime.now(UTC),
        channel="positions",
        event_type="position.updated",
        scope=EventScope(login=5555, group="real\\eur\\std"),
    )
    ev_other_server = ev_ok.model_copy(update={"server_id": "srv_2"})
    ev_denied_group = ev_ok.model_copy(update={"scope": EventScope(login=1001, group="real\\eur\\vip")})
    assert authz.is_event_allowed(pa, ev_ok) is True
    assert authz.is_event_allowed(pa, ev_other_server) is False
    assert authz.is_event_allowed(pa, ev_denied_group) is False


def test_admin_auth_lockout_and_csrf(tmp_path: Path) -> None:
    store = AtomicJsonStore()
    audit = JsonlLogger(tmp_path / "logs", "security")
    adm = AdminAuthManager(tmp_path / "admins.json", store, audit, max_failed_attempts=2)
    assert adm.has_any_admin() is False
    adm.bootstrap_admin("rootadmin", "StrongAdminPass!2026")
    assert adm.has_any_admin() is True

    for _ in range(2):
        with pytest.raises(AuthenticationError):
            adm.login("rootadmin", "wrong")
    # Now locked even with correct password
    with pytest.raises(AuthenticationError):
        adm.login("rootadmin", "StrongAdminPass!2026")

    # Fresh manager reset test with DPAPI + TOTP
    vault = DpapiSecretStore(tmp_path / "vault.dat")
    adm2 = AdminAuthManager(tmp_path / "admins2.json", store, audit, secret_store=vault)
    totp_info = adm2.bootstrap_admin("admin2", "StrongAdminPass!2026", enable_totp=True)
    assert totp_info is not None and "otpauth://totp/" in totp_info["otpauth_uri"]
    with pytest.raises(AuthenticationError):
        adm2.login("admin2", "StrongAdminPass!2026", totp_code="000000")
    code = compute_totp(totp_info["secret"])
    sess = adm2.login("admin2", "StrongAdminPass!2026", totp_code=code)
    assert adm2.validate_session(sess.session_id, csrf_token=sess.csrf_token, require_csrf=True).username == "admin2"
    with pytest.raises(AuthenticationError):
        adm2.validate_session(sess.session_id, csrf_token="bad_csrf", require_csrf=True)


def test_offline_ed25519_license_perpetual_machineguid_transfer_and_degraded(tmp_path: Path) -> None:
    priv = Ed25519PrivateKey.generate()
    pub_bytes = priv.public_key().public_bytes_raw()
    audit = JsonlLogger(tmp_path / "logs", "security")
    lic_path = tmp_path / "license.lic"
    verifier = OfflineLicenseVerifier(
        lic_path,
        pub_bytes,
        audit,
        policy_hooks=LicensePolicyHooks(enforce_machine_binding=True, enforce_expiry=False, degraded_mode_on_invalid=True),
    )
    # Missing license enters read-only degraded mode with ZERO new server connections allowed (OD-06)
    st0 = verifier.get_status()
    assert st0["valid"] is False and st0["degraded_mode"] is True and st0["max_mt5_servers"] == 0
    assert st0["allow_new_connections"] is False
    assert verifier.can_establish_new_connections() is False
    verifier.assert_valid_for_servers(0)
    with pytest.raises(LicenseError):
        verifier.assert_valid_for_servers(1)

    cur_guid = read_windows_machine_guid()
    payload = LicensePayload(
        license_id="lic_perp_01",
        customer_name="Test Broker",
        issued_at_utc=datetime.now(UTC) - timedelta(days=1),
        perpetual=True,
        expires_at_utc=None,
        max_activations=2,
        max_mt5_servers=3,
        binding={"machine_guids": [cur_guid, "other-machine-guid"]},
    )
    sig = base64.b64encode(priv.sign(canonical_license_bytes(payload))).decode("ascii")
    raw_doc = json.dumps({"payload": payload.model_dump(mode="json"), "signature_alg": "Ed25519", "signature_b64": sig})

    activated = verifier.activate(raw_doc)
    assert activated.perpetual is True
    assert verifier.get_status()["valid"] is True
    verifier.assert_valid_for_servers(3)
    with pytest.raises(LicenseError):
        verifier.assert_valid_for_servers(4)

    # Offline transfer deactivation removes license & returns receipt
    receipt = verifier.deactivate_for_transfer()
    assert receipt["license_id"] == "lic_perp_01" and len(receipt["receipt_sha256"]) == 64
    assert verifier.get_status()["valid"] is False

    # Wrong MachineGuid fails binding
    bad_guid_payload = payload.model_copy(update={"license_id": "lic_bad_guid", "binding": {"machine_guids": ["nonexistent-guid"]}})
    sig2 = base64.b64encode(priv.sign(canonical_license_bytes(bad_guid_payload))).decode("ascii")
    bad_guid_doc = json.dumps({"payload": bad_guid_payload.model_dump(mode="json"), "signature_alg": "Ed25519", "signature_b64": sig2})
    with pytest.raises(LicenseError):
        verifier.activate(bad_guid_doc)

    # Tampered signature fails
    bad_doc = json.loads(raw_doc)
    bad_doc["payload"]["max_mt5_servers"] = 99
    with pytest.raises(LicenseError):
        verifier.activate(json.dumps(bad_doc))
