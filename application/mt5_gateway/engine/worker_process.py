"""Isolated OS worker subprocess owning one MT5Manager.ManagerAPI instance."""

from __future__ import annotations

import json
import os
import queue
import socket
import sys
import threading
import time

from mt5_gateway.core.errors import GatewayError
from mt5_gateway.engine.worker_protocol import (
    WorkerBootstrapPayload,
    WorkerEventFrame,
    WorkerHello,
    WorkerRpcRequest,
    WorkerRpcResponse,
)


def _send_line(sock: socket.socket, send_lock: threading.Lock, obj: dict) -> None:
    raw = (json.dumps(obj, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")
    with send_lock:
        sock.sendall(raw)


def run_worker(bootstrap: WorkerBootstrapPayload) -> int:
    event_q: queue.Queue[dict] = queue.Queue(maxsize=10_000)
    sdk_lock = threading.Lock()
    send_lock = threading.Lock()
    stop_ev = threading.Event()

    sock = socket.create_connection((bootstrap.supervisor_host, bootstrap.supervisor_port), timeout=15.0)
    sock.settimeout(None)
    hello = WorkerHello(
        server_id=bootstrap.server_id,
        ipc_auth_token=bootstrap.ipc_auth_token,
        pid=os.getpid(),
    )
    _send_line(sock, send_lock, hello.model_dump(mode="json"))

    try:
        from mt5_gateway.engine.mt5_adapter import MT5ReadOnlyAdapter
    except Exception as exc:
        _send_line(
            sock,
            send_lock,
            WorkerEventFrame(
                server_id=bootstrap.server_id,
                channel="server",
                event_type="server.connect_failed",
                data={"code": "MT5_SDK_MISSING", "message": f"MT5Manager SDK unavailable: {exc}"},
            ).model_dump(mode="json"),
        )
        return 3

    adapter = MT5ReadOnlyAdapter(bootstrap, event_q)
    try:
        adapter.connect()
        _send_line(
            sock,
            send_lock,
            WorkerEventFrame(
                server_id=bootstrap.server_id,
                channel="server",
                event_type="server.connected",
                data={"pump_mode": bootstrap.pump_mode},
            ).model_dump(mode="json"),
        )
    except GatewayError as exc:
        _send_line(
            sock,
            send_lock,
            WorkerEventFrame(
                server_id=bootstrap.server_id,
                channel="server",
                event_type="server.connect_failed",
                data={"code": exc.error_code, "message": exc.message, "mt5_retcode": exc.mt5_retcode},
            ).model_dump(mode="json"),
        )
        return 2

    def _event_forwarder() -> None:
        while not stop_ev.is_set():
            try:
                ev = event_q.get(timeout=0.25)
            except queue.Empty:
                continue
            frame = WorkerEventFrame(**ev)
            try:
                _send_line(sock, send_lock, frame.model_dump(mode="json"))
            except OSError:
                stop_ev.set()
                break

    ev_thread = threading.Thread(target=_event_forwarder, name=f"ev-{bootstrap.server_id}", daemon=True)
    ev_thread.start()

    try:
        rfile = sock.makefile("r", encoding="utf-8")
        for line in rfile:
            if not line.strip():
                continue
            try:
                req = WorkerRpcRequest.model_validate_json(line)
            except Exception as exc:
                err_resp = WorkerRpcResponse(
                    req_id="invalid",
                    ok=False,
                    error_code="INVALID_IPC_FRAME",
                    error_message=f"Malformed IPC request frame: {exc}",
                )
                _send_line(sock, send_lock, err_resp.model_dump(mode="json"))
                continue
            if req.op == "__shutdown__":
                break
            try:
                with sdk_lock:
                    result = adapter.dispatch(req.op, req.params)
                resp = WorkerRpcResponse(req_id=req.req_id, ok=True, result=result)
            except GatewayError as exc:
                resp = WorkerRpcResponse(
                    req_id=req.req_id,
                    ok=False,
                    error_code=exc.error_code,
                    error_message=exc.message,
                    mt5_retcode=exc.mt5_retcode,
                )
            except Exception as exc:
                resp = WorkerRpcResponse(
                    req_id=req.req_id,
                    ok=False,
                    error_code="WORKER_INTERNAL_ERROR",
                    error_message=str(exc),
                )
            _send_line(sock, send_lock, resp.model_dump(mode="json"))
    finally:
        stop_ev.set()
        time.sleep(0.05)
        try:
            with sdk_lock:
                adapter.disconnect()
        except Exception:
            pass
        try:
            sock.close()
        except OSError:
            pass
    return 0


def main() -> int:
    line = sys.stdin.readline()
    if not line:
        return 1
    payload = WorkerBootstrapPayload.model_validate_json(line)
    return run_worker(payload)


if __name__ == "__main__":
    raise SystemExit(main())
