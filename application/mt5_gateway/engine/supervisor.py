"""Multi-server worker supervisor managing isolated MT5 subprocesses over local IPC."""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import random
import secrets
import sys
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from mt5_gateway.core.config_schemas import ServerDefinition, ServersConfig
from mt5_gateway.core.errors import GatewayError, NotFoundError, ServerUnavailableError
from mt5_gateway.core.models import ServerPublicInfo
from mt5_gateway.core.paths import GatewayPaths
from mt5_gateway.engine.event_pipeline import EventPipeline
from mt5_gateway.engine.worker_protocol import (
    WorkerBootstrapPayload,
    WorkerEventFrame,
    WorkerHello,
    WorkerRpcRequest,
    WorkerRpcResponse,
)
from mt5_gateway.security.licensing import OfflineLicenseVerifier
from mt5_gateway.storage.atomic_json import AtomicJsonStore
from mt5_gateway.storage.audit_log import JsonlLogger
from mt5_gateway.storage.dpapi_secrets import DpapiSecretStore


@dataclass
class _ManagedWorker:
    definition: ServerDefinition
    state: str = "disabled"  # disabled | connecting | connected | reconnecting | disconnected | degraded
    last_connected_at_utc: datetime | None = None
    last_error_code: int | None = None
    last_error_message: str | None = None
    reconnect_attempts: int = 0
    ipc_token: str = ""
    process: asyncio.subprocess.Process | None = None
    reader: asyncio.StreamReader | None = None
    writer: asyncio.StreamWriter | None = None
    pending: dict[str, asyncio.Future[WorkerRpcResponse]] = field(default_factory=dict)
    task: asyncio.Task[None] | None = None
    stop_requested: bool = False


class WorkerSupervisor:
    """Supervises one isolated subprocess per enabled MT5 Manager server."""

    def __init__(
        self,
        paths: GatewayPaths,
        json_store: AtomicJsonStore,
        secret_store: DpapiSecretStore,
        license_verifier: OfflineLicenseVerifier,
        event_pipeline: EventPipeline,
        connection_logger: JsonlLogger,
    ) -> None:
        self._paths = paths
        self._store = json_store
        self._secrets = secret_store
        self._license = license_verifier
        self._events = event_pipeline
        self._log = connection_logger
        self._heartbeat_interval_s = 10.0
        self._heartbeat_timeout_s = 30.0
        self._workers: dict[str, _ManagedWorker] = {}
        self._ipc_server: asyncio.AbstractServer | None = None
        self._ipc_port: int = 0
        self._login_group_cache: dict[tuple[str, int], str] = {}
        self._heartbeat_task: asyncio.Task[None] | None = None
        self._started = False

    def resolve_cached_login_group(self, server_id: str, login: int) -> str | None:
        return self._login_group_cache.get((server_id, login))

    def update_login_group_cache(self, server_id: str, users: list[dict[str, Any]]) -> None:
        for u in users:
            login = u.get("login")
            grp = u.get("group")
            if isinstance(login, int) and isinstance(grp, str):
                self._login_group_cache[(server_id, login)] = grp

    async def start(self) -> None:
        """Start local authenticated IPC listener and spawn enabled server workers."""
        if self._started:
            return
        self._events.bind_loop(asyncio.get_running_loop())
        self._events.set_login_group_resolver(self.resolve_cached_login_group)
        self._ipc_server = await asyncio.start_server(
            self._handle_ipc_client, "127.0.0.1", 0, limit=64 * 1024 * 1024
        )
        sock = self._ipc_server.sockets[0]
        self._ipc_port = int(sock.getsockname()[1])
        self._started = True
        self._heartbeat_task = asyncio.create_task(self._heartbeat_loop(), name="sup-heartbeat")
        await self.reload_servers()

    async def _heartbeat_loop(self) -> None:
        while self._started:
            await asyncio.sleep(self._heartbeat_interval_s)
            for srv_id, mw in list(self._workers.items()):
                if mw.state == "connected" and mw.writer is not None:
                    try:
                        await self.call(srv_id, "ping", timeout_s=self._heartbeat_timeout_s)
                    except Exception as exc:
                        self._log.log("worker.heartbeat_failed", level="WARN", server_id=srv_id, error=str(exc))
                        if mw.process is not None and mw.process.returncode is None:
                            mw.process.terminate()

    async def stop(self) -> None:
        """Gracefully shut down all workers and close the IPC server."""
        self._started = False
        if self._heartbeat_task is not None:
            self._heartbeat_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._heartbeat_task
            self._heartbeat_task = None
        for srv_id in list(self._workers.keys()):
            await self.stop_server(srv_id)
        if self._ipc_server is not None:
            self._ipc_server.close()
            await self._ipc_server.wait_closed()
            self._ipc_server = None

    async def reload_servers(self) -> None:
        if not self._started:
            return
        servers_cfg, _ = self._store.read_model(
            self._paths.config_dir / "servers.json", ServersConfig, default_factory=ServersConfig
        )
        lic_status = self._license.get_status()
        lic_valid = bool(lic_status["valid"])
        max_allowed = int(lic_status.get("max_mt5_servers", 0)) if lic_valid else 0

        desired = {s.server_id: s for s in servers_cfg.servers}
        for old_id in list(self._workers.keys()):
            if old_id not in desired:
                await self.stop_server(old_id)
                del self._workers[old_id]

        enabled_started = 0
        for srv_id, sdef in desired.items():
            existing = self._workers.get(srv_id)
            if existing is None:
                mw = _ManagedWorker(definition=sdef, state="disabled" if not sdef.enabled else "disconnected")
                self._workers[srv_id] = mw
                if sdef.enabled:
                    if not lic_valid:
                        mw.state = "degraded"
                        mw.last_error_message = (
                            f"Degraded mode: new MT5 server connections disabled ({lic_status.get('reason', 'invalid_license')})."
                        )
                        self._log.log("worker.blocked_degraded_mode", level="WARN", server_id=srv_id)
                    elif enabled_started < max_allowed:
                        self._start_worker_loop(mw)
                        enabled_started += 1
                    else:
                        mw.state = "degraded"
                        mw.last_error_message = f"License limit ({max_allowed}) reached."
            else:
                existing.definition = sdef
                already_connected = existing.state == "connected" and existing.task is not None and not existing.task.done()
                if not sdef.enabled and existing.task is not None:
                    await self.stop_server(srv_id)
                elif sdef.enabled:
                    if already_connected:
                        enabled_started += 1
                    elif not lic_valid:
                        existing.state = "degraded"
                        existing.last_error_message = (
                            f"Degraded mode: new MT5 server connections disabled ({lic_status.get('reason', 'invalid_license')})."
                        )
                        self._log.log("worker.blocked_degraded_mode", level="WARN", server_id=srv_id)
                    elif enabled_started < max_allowed:
                        if existing.task is None or existing.task.done():
                            self._start_worker_loop(existing)
                        enabled_started += 1
                    else:
                        existing.state = "degraded"
                        existing.last_error_message = f"License limit ({max_allowed}) reached."

    def _start_worker_loop(self, mw: _ManagedWorker) -> None:
        mw.stop_requested = False
        mw.task = asyncio.create_task(self._worker_lifecycle_loop(mw), name=f"sup-{mw.definition.server_id}")

    async def stop_server(self, server_id: str) -> None:
        mw = self._workers.get(server_id)
        if mw is None:
            return
        mw.stop_requested = True
        if mw.writer is not None:
            try:
                req = WorkerRpcRequest(req_id="shutdown", op="__shutdown__", params={})
                mw.writer.write((req.model_dump_json() + "\n").encode("utf-8"))
                await mw.writer.drain()
            except Exception:
                pass
        if mw.task is not None:
            mw.task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await mw.task
            mw.task = None
        if mw.process is not None and mw.process.returncode is None:
            mw.process.terminate()
            with contextlib.suppress(Exception):
                await asyncio.wait_for(mw.process.wait(), timeout=5.0)
        mw.process = None
        mw.state = "disabled" if not mw.definition.enabled else "disconnected"

    async def _worker_lifecycle_loop(self, mw: _ManagedWorker) -> None:
        srv_id = mw.definition.server_id
        delay = mw.definition.reconnect_min_delay_s
        while not mw.stop_requested and self._started:
            lic_status = self._license.get_status()
            if not lic_status["valid"]:
                mw.state = "degraded"
                mw.last_error_message = (
                    f"Degraded mode: new MT5 server connections blocked ({lic_status.get('reason', 'invalid_license')})."
                )
                self._log.log("worker.blocked_degraded_mode", level="WARN", server_id=srv_id)
                break
            mw.state = "connecting" if mw.reconnect_attempts == 0 else "reconnecting"
            pwd = self._secrets.get_secret(mw.definition.password_secret_id)
            if not pwd:
                mw.state = "degraded"
                mw.last_error_message = "Missing password in local DPAPI secret vault."
                self._log.log("worker.missing_secret", level="ERROR", server_id=srv_id)
                await asyncio.sleep(5.0)
                continue

            mw.ipc_token = secrets.token_urlsafe(32)
            data_path = str(self._paths.server_mt5_data_path(srv_id))
            bootstrap = WorkerBootstrapPayload(
                server_id=srv_id,
                data_path=data_path,
                supervisor_host="127.0.0.1",
                supervisor_port=self._ipc_port,
                ipc_auth_token=mw.ipc_token,
                address=mw.definition.address,
                manager_login=mw.definition.manager_login,
                password=pwd,
                pump_mode=mw.definition.pump_mode,
                connect_timeout_ms=mw.definition.connect_timeout_ms,
                tick_symbols_mode=mw.definition.tick_symbols_mode,
                tick_symbols=mw.definition.tick_symbols,
                enable_book_stream=mw.definition.enable_book_stream,
                enable_unverified_experimental_sinks=mw.definition.enable_unverified_experimental_sinks,
            )
            env = os.environ.copy()
            app_root = str(Path(__file__).resolve().parents[2])
            existing_pp = env.get("PYTHONPATH", "")
            env["PYTHONPATH"] = f"{app_root}{os.pathsep}{existing_pp}" if existing_pp else app_root

            proc = await asyncio.create_subprocess_exec(
                sys.executable,
                "-m",
                "mt5_gateway.engine.worker_process",
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.PIPE,
                env=env,
            )
            mw.process = proc
            if proc.stdin is not None:
                proc.stdin.write((bootstrap.model_dump_json() + "\n").encode("utf-8"))
                await proc.stdin.drain()
                proc.stdin.close()

            rc = await proc.wait()
            stderr_tail = ""
            if proc.stderr is not None:
                with contextlib.suppress(Exception):
                    err_bytes = await proc.stderr.read()
                    stderr_tail = err_bytes.decode("utf-8", errors="replace")[-1000:]
            mw.process = None
            mw.writer = None
            for fut in mw.pending.values():
                if not fut.done():
                    fut.set_exception(ServerUnavailableError(f"Server {srv_id} worker disconnected."))
            mw.pending.clear()

            if mw.stop_requested:
                break

            mw.reconnect_attempts += 1
            mw.state = "disconnected"
            if stderr_tail and not mw.last_error_message:
                mw.last_error_message = stderr_tail.splitlines()[-1]
            self._log.log("worker.exited", level="WARN", server_id=srv_id, returncode=rc, stderr=stderr_tail)
            jitter = random.uniform(0.0, 0.5)
            await asyncio.sleep(min(delay + jitter, mw.definition.reconnect_max_delay_s))
            delay = min(delay * 2.0, mw.definition.reconnect_max_delay_s)

    async def _handle_ipc_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        mw: _ManagedWorker | None = None
        try:
            hello_line = await asyncio.wait_for(reader.readline(), timeout=10.0)
            if not hello_line:
                writer.close()
                return
            hello = WorkerHello.model_validate_json(hello_line.decode("utf-8"))
            mw = self._workers.get(hello.server_id)
            if mw is None or not mw.ipc_token or not secrets.compare_digest(mw.ipc_token, hello.ipc_auth_token):
                self._log.log("worker.ipc_auth_failed", level="WARN", server_id=hello.server_id)
                writer.close()
                return
            # Consume one-time bootstrap token so no second connection can impersonate this worker
            mw.ipc_token = ""

            mw.reader = reader
            mw.writer = writer
            mw.state = "connecting"
            self._log.log("worker.ipc_connected", server_id=hello.server_id, pid=hello.pid)

            while True:
                line = await reader.readline()
                if not line:
                    break
                msg = json.loads(line.decode("utf-8"))
                kind = msg.get("kind")
                if kind == "resp":
                    resp = WorkerRpcResponse.model_validate(msg)
                    fut = mw.pending.pop(resp.req_id, None)
                    if fut is not None and not fut.done():
                        fut.set_result(resp)
                elif kind == "event":
                    ev = WorkerEventFrame.model_validate(msg)
                    if ev.event_type == "server.connect_failed":
                        mw.state = "degraded"
                        mw.last_error_code = ev.data.get("mt5_retcode")
                        mw.last_error_message = ev.data.get("message")
                    elif ev.event_type == "server.connected":
                        mw.state = "connected"
                        mw.last_connected_at_utc = datetime.now(UTC)
                        mw.reconnect_attempts = 0
                        mw.last_error_code = None
                        mw.last_error_message = None
                    elif ev.event_type == "server.disconnected":
                        mw.state = "reconnecting"
                    self._events.publish(
                        server_id=ev.server_id,
                        channel=ev.channel,
                        event_type=ev.event_type,
                        login=ev.login,
                        group=ev.group,
                        symbol=ev.symbol,
                        data=ev.data,
                    )
        except Exception as exc:
            self._log.log("worker.ipc_error", level="WARN", error=str(exc))
        finally:
            writer.close()
            with contextlib.suppress(Exception):
                await writer.wait_closed()

    def list_server_statuses(self, allowed_server_ids: set[str] | None = None) -> list[ServerPublicInfo]:
        result: list[ServerPublicInfo] = []
        for srv_id, mw in self._workers.items():
            if allowed_server_ids is not None and srv_id not in allowed_server_ids:
                continue
            result.append(
                ServerPublicInfo(
                    server_id=srv_id,
                    display_name=mw.definition.display_name,
                    state=mw.state,  # type: ignore[arg-type]
                    last_connected_at_utc=mw.last_connected_at_utc,
                    last_error_code=mw.last_error_code,
                    last_error_message=mw.last_error_message,
                    reconnect_attempts=mw.reconnect_attempts,
                )
            )
        return result

    def has_server(self, server_id: str) -> bool:
        return server_id in self._workers

    async def call(self, server_id: str, op: str, params: dict[str, Any] | None = None, timeout_s: float = 30.0) -> Any:
        mw = self._workers.get(server_id)
        if mw is None:
            raise NotFoundError(f"Unknown server_id: {server_id}")
        if mw.writer is None or mw.state not in ("connected", "connecting"):
            raise ServerUnavailableError(f"Server {server_id} is currently {mw.state}.")

        req_id = uuid.uuid4().hex
        req = WorkerRpcRequest(req_id=req_id, op=op, params=params or {})
        loop = asyncio.get_running_loop()
        fut: asyncio.Future[WorkerRpcResponse] = loop.create_future()
        mw.pending[req_id] = fut
        try:
            mw.writer.write((req.model_dump_json() + "\n").encode("utf-8"))
            await mw.writer.drain()
            resp = await asyncio.wait_for(fut, timeout=timeout_s)
        finally:
            mw.pending.pop(req_id, None)

        if not resp.ok:
            if resp.error_code == "NOT_FOUND":
                raise NotFoundError(resp.error_message or "Not found", mt5_retcode=resp.mt5_retcode)
            if resp.error_code == "SERVER_UNAVAILABLE":
                raise ServerUnavailableError(resp.error_message or "Server unavailable", mt5_retcode=resp.mt5_retcode)
            raise GatewayError(
                resp.error_message or "Worker call failed",
                error_code=resp.error_code or "MT5_SDK_ERROR",
                status_code=502,
                mt5_retcode=resp.mt5_retcode,
            )
        return resp.result
