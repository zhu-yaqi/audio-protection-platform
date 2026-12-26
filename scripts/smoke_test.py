#!/usr/bin/env python3
"""Real loopback HTTP smoke test for a fully installed CPU release."""
from __future__ import annotations

import argparse
import hashlib
import http.cookiejar
import json
import os
import secrets
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MESSAGE = "11001010110100101101001011010010"
APC_MESSAGE = "W6 clean install acceptance"


class SmokeFailure(Exception):
    pass


def check(condition: bool, message: str) -> None:
    if not condition:
        raise SmokeFailure(message)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "deployment/config/app.cloud.local.json")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.expanduser().absolute()
    if output.exists():
        raise SystemExit("refusing to overwrite an existing smoke report")
    raw = json.loads(args.config.expanduser().read_text(encoding="utf-8"))
    base_paths = Path(raw.get("paths_base", str(ROOT / "deployment")))
    base_paths = (base_paths if base_paths.is_absolute() else (ROOT / base_paths)).resolve()
    runtime = Path(raw["runtime"]["runtime_dir"])
    runtime = runtime if runtime.is_absolute() else (base_paths / runtime).resolve()
    creds_path = runtime / "local_credentials.txt"
    if not creds_path.is_file():
        raise SystemExit(f"credentials file missing: {creds_path}")
    credentials = {}
    for line in creds_path.read_text(encoding="utf-8").splitlines():
        if line.startswith("admin / "):
            credentials["admin"] = line.split(" / ", 1)[1].split()[0]
        elif line.startswith("teacher / "):
            credentials["teacher"] = line.split(" / ", 1)[1].split()[0]
    if set(credentials) != {"admin", "teacher"}:
        raise SystemExit("could not read admin/teacher credentials")
    port = int(raw["server"]["port"])
    base = f"http://127.0.0.1:{port}"
    opener = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
        urllib.request.ProxyHandler({}),
    )
    report = {
        "schema": "audio-protection-w6-smoke-v1",
        "scope": "real HTTP through the installed CPU gateway and both isolated workers; loopback only",
        "base_url": base,
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "checks": [],
        "services_started_by_this_script": False,
    }
    started_all = time.monotonic()
    artifact_urls = []

    def request(path: str, data: bytes | None = None, headers: dict | None = None,
                timeout: float = 220.0) -> tuple[int, bytes, dict]:
        req = urllib.request.Request(base + path, data=data, headers=headers or {})
        try:
            with opener.open(req, timeout=timeout) as response:
                return response.status, response.read(), dict(response.headers)
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read(), dict(exc.headers or {})

    def json_request(path: str, payload: dict | None = None, timeout: float = 30.0):
        data = None
        headers = {}
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        status, body, hdr = request(path, data, headers, timeout=timeout)
        try:
            parsed = json.loads(body)
        except json.JSONDecodeError:
            parsed = None
        return status, parsed, body, hdr

    def upload(endpoint: str, audio: bytes, filename: str, fields: dict,
               timeout: float = 220.0):
        boundary = "smoke" + secrets.token_hex(16)
        chunks = []
        for name, value in fields.items():
            chunks.append(
                f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
            )
        chunks.append(
            (f'--{boundary}\r\nContent-Disposition: form-data; name="audio"; '
             f'filename="{filename}"\r\nContent-Type: audio/wav\r\n\r\n').encode()
        )
        chunks.append(audio)
        chunks.append(f"\r\n--{boundary}--\r\n".encode())
        body = b"".join(chunks)
        began = time.monotonic()
        status, payload, _ = request(
            endpoint, body, {"Content-Type": f"multipart/form-data; boundary={boundary}"}, timeout
        )
        elapsed = round(time.monotonic() - began, 3)
        try:
            parsed = json.loads(payload)
        except json.JSONDecodeError:
            parsed = None
        if status != 200:
            err = (parsed or {}).get("error_type") if isinstance(parsed, dict) else None
            raise SmokeFailure(f"{endpoint} returned HTTP {status} error_type={err}")
        if not isinstance(parsed, dict) or parsed.get("status") != "ok":
            raise SmokeFailure(f"{endpoint} did not return status=ok")
        return parsed, elapsed

    def stage(name: str, fn):
        try:
            detail = fn()
        except Exception as exc:
            report["checks"].append({"name": name, "status": "fail",
                                     "error": f"{type(exc).__name__}: {exc}"})
            raise
        entry = {"name": name, "status": "pass"}
        if isinstance(detail, dict):
            entry.update(detail)
        report["checks"].append(entry)
        return detail

    try:
        def public_checks():
            status, body, _ = request("/api/health")
            check(status == 200 and json.loads(body).get("status") == "ok", "health not ok")
            status, payload, _, _ = json_request("/api/status")
            check(status == 401 and (payload or {}).get("error_type") == "AUTH_REQUIRED",
                  "unauthenticated status was not rejected with 401")
            status, _, _ = request("/api/docs")
            check(status == 404, "/api/docs should be disabled in cloud config")
            status, _, _ = request("/assets/samples/wavmark_demo_8s.wav")
            check(status == 404, "direct sample path must not be public")
            status, _, _ = request("/assets/cases/apc_phase4_paper_vs_repro.png")
            check(status == 404, "direct case image path must not be public")
            return {"unauthenticated_api": 401, "docs": 404, "direct_assets": 404}

        def admin_login():
            data = json.dumps({"username": "admin", "password": credentials["admin"]}).encode()
            status, body, hdr = request(
                "/api/auth/login", data, {"Content-Type": "application/json"}
            )
            check(status == 200, f"admin login returned HTTP {status}")
            check(any(key.lower() == "set-cookie" for key in hdr), "login missing cookie")
            status, me, _, _ = json_request("/api/auth/me")
            check(status == 200 and me["user"]["username"] == "admin" and me["user"]["role"] == "admin",
                  "admin identity mismatch")
            status, status_payload, _, _ = json_request("/api/status")
            check(status == 200 and status_payload.get("apc", {}).get("available") is True,
                  "APC status not available")
            models = {m["key"]: m for m in status_payload.get("wavmark", {}).get("models", [])}
            check(set(models) == {"official", "wavmark_cv"}, "WavMark model set mismatch")
            check(all(m.get("available") for m in models.values()), "a WavMark model is unavailable")
            check(models["wavmark_cv"].get("step") == 69350, "CV step is not 69350")
            return {"role": "admin", "models_available": sorted(models)}

        def apc_flow():
            status, public_key, _ = request("/api/apc/public-key")
            check(status == 200 and len(public_key) == 32, "APC public key is not 32 bytes")
            status, info, _, _ = json_request("/api/apc/info")
            check(status == 200 and info.get("public_key_sha256") == hashlib.sha256(public_key).hexdigest(),
                  "APC public-key info mismatch")
            sample = (ROOT / "deployment/frontend/assets/samples/apc_demo_10s.wav").read_bytes()
            signed, sign_time = upload(
                "/api/apc/sign", sample, "apc_demo_10s.wav", {"message": APC_MESSAGE}
            )
            check(signed.get("verified") is True and signed.get("closed_loop_verified") is True,
                  "APC closed-loop sign verification failed")
            check(signed.get("signature_status") == "valid" and signed.get("message") == APC_MESSAGE,
                  "APC sign response message/signature mismatch")
            wm_url = signed["files"]["watermarked_wav"]
            status, wm_bytes, _ = request(wm_url)
            check(status == 200 and wm_bytes.startswith(b"RIFF"), "watermarked WAV download failed")
            artifact_urls.append(wm_url)
            verified, verify_time = upload(
                "/api/apc/verify", wm_bytes, "signed.wav", {"use_server_key": "true"}
            )
            check(verified.get("verified") is True and verified.get("message") == APC_MESSAGE,
                  "APC re-verification of downloaded WAV failed")
            unsigned, fail_time = upload(
                "/api/apc/verify", sample, "original.wav", {"use_server_key": "true"}
            )
            check(unsigned.get("verified") is False, "unsigned original unexpectedly verified")
            check(unsigned.get("error_type") in {"SIGNATURE_INVALID", "RS_DECODE_FAILED", "NOT_VERIFIED"},
                  f"unexpected unsigned error_type={unsigned.get('error_type')}")
            status, result_json, _ = request(signed["files"]["result_json"])
            check(status == 200 and json.loads(result_json).get("verified") is True,
                  "APC artifact result.json mismatch")
            artifact_urls.append(signed["files"]["result_json"])
            return {
                "sign_seconds": sign_time, "verify_seconds": verify_time,
                "unsigned_check_seconds": fail_time,
                "signed_verified": True, "unsigned_verified": False,
                "unsigned_error_type": unsigned.get("error_type"),
            }

        def wavmark_flow():
            sample = (ROOT / "deployment/frontend/assets/samples/wavmark_demo_8s.wav").read_bytes()
            results = {}
            for model in ("official", "wavmark_cv"):
                encoded, enc_time = upload(
                    "/api/wavmark/encode", sample, "wavmark_demo_8s.wav",
                    {"message": MESSAGE, "model": model},
                )
                check(encoded.get("model", {}).get("key") == model, f"{model}: response model mismatch")
                if model == "wavmark_cv":
                    check(encoded["model"].get("checkpoint_step") == 69350, "CV response step mismatch")
                check(encoded.get("protocol", {}).get("encoded_segments", 0) >= 1,
                      f"{model}: no encoded segments")
                wm_url = encoded["files"]["watermarked_wav"]
                status, wm_bytes, _ = request(wm_url)
                check(status == 200 and wm_bytes.startswith(b"RIFF"), f"{model}: watermarked WAV download failed")
                artifact_urls.append(wm_url)
                decoded, dec_time = upload(
                    "/api/wavmark/decode", wm_bytes, "encoded.wav",
                    {"message": MESSAGE, "model": model},
                )
                metrics = decoded.get("metrics") or {}
                encode_metrics = encoded.get("metrics") or {}
                ber = metrics.get("ber_percent")
                exact = metrics.get("exact_match")
                check(isinstance(ber, (int, float)), f"{model}: missing BER")
                check(isinstance(exact, bool), f"{model}: missing exact_match")
                check(metrics.get("bit_count") == 32, f"{model}: bit_count is not 32")
                status, result_json, _ = request(encoded["files"]["result_json"])
                check(status == 200, f"{model}: result.json missing")
                artifact_urls.append(encoded["files"]["result_json"])
                results[model] = {
                    "encode_seconds": enc_time,
                    "decode_seconds": dec_time,
                    "ber_percent": ber,
                    "exact_match": exact,
                    "decode_status": decoded.get("decode_status"),
                    "watermark_detected": decoded.get("watermark_detected"),
                    "encoded_segments": encoded["protocol"].get("encoded_segments"),
                    "skipped_segments": encoded["protocol"].get("skipped_segments"),
                    "tail_seconds": encoded["protocol"].get("tail_seconds_unwatermarked"),
                    "snr_db": encode_metrics.get("snr_db"),
                    "pesq": encode_metrics.get("pesq"),
                    "result_json_contains_private_path": any(
                        token in result_json.decode("utf-8", "ignore")
                        for token in ("apc_demo.sk", "session_secret", "/" + "media" + "/")
                    ),
                }
                check(not results[model]["result_json_contains_private_path"],
                      f"{model}: result.json leaked a private path token")
            mismatch = any(not item["exact_match"] for item in results.values())
            report["algorithm_roundtrip_status"] = (
                "completed_with_decode_mismatches" if mismatch else "exact"
            )
            return {"models": results}

        def cases_flow():
            status, cases, _, _ = json_request("/api/cases")
            check(status == 200 and {"apc", "wavmark", "sources"} <= set(cases), "cases payload incomplete")
            check(len(cases["sources"]) >= 10, "cases source list is too short")
            status, png, _ = request("/api/cases-assets/apc_phase4_paper_vs_repro.png")
            check(status == 200 and png.startswith(b"\x89PNG\r\n\x1a\n"), "case image download failed")
            status, wav, _ = request("/api/samples/wavmark_demo_8s.wav")
            check(status == 200 and wav.startswith(b"RIFF"), "sample audio download failed")
            return {"case_sources": len(cases["sources"]),
                    "case_image_bytes": len(png), "sample_audio_bytes": len(wav)}

        def teacher_flow():
            status, _, _ = request("/api/auth/logout", b"")
            check(status == 200, "admin logout failed")
            status, payload, _, _ = json_request("/api/status")
            check(status == 401, "status still accessible after logout")
            for url in artifact_urls:
                status, _, _ = request(url)
                check(status == 401, f"artifact remained public after logout: {url}")
            data = json.dumps({"username": "teacher", "password": credentials["teacher"]}).encode()
            status, _, _ = request("/api/auth/login", data, {"Content-Type": "application/json"})
            check(status == 200, "teacher login failed")
            status, me, _, _ = json_request("/api/auth/me")
            check(status == 200 and me["user"]["username"] == "teacher" and me["user"]["role"] == "teacher",
                  "teacher identity mismatch")
            status, _, _, _ = json_request("/api/status")
            check(status == 200, "teacher cannot access status")
            status, _, _, _ = json_request("/api/cases")
            check(status == 200, "teacher cannot access cases")
            status, _, _ = request("/api/auth/logout", b"")
            check(status == 200, "teacher logout failed")
            status, _, _, _ = json_request("/api/status")
            check(status == 401, "status accessible after teacher logout")
            return {"role": "teacher", "access": "ok", "artifact_after_logout": 401}

        stage("public_and_protected_routes", public_checks)
        stage("admin_login_and_status", admin_login)
        stage("apc_sign_verify_and_failure", apc_flow)
        stage("wavmark_official_and_cv_roundtrip", wavmark_flow)
        stage("cases_and_protected_assets", cases_flow)
        stage("teacher_role_and_logout", teacher_flow)
        report["status"] = (
            "completed_with_decode_mismatches"
            if report.get("algorithm_roundtrip_status") == "completed_with_decode_mismatches"
            else "pass"
        )
    except Exception as exc:
        report.setdefault("errors", []).append(f"{type(exc).__name__}: {exc}")
        report["status"] = "fail"
    finally:
        report["elapsed_seconds"] = round(time.monotonic() - started_all, 3)
        report["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
        print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
