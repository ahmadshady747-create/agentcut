"""Tests for AgentCut v4.1.0 Round 1 Critical Fixes:
1. Pipe deadlock prevention (concurrent stderr reader + kill FFmpeg on exception)
2. Temp directory cleanup in flat_reels.render_flat_reels_frame & browser_render.render_browser_page
3. Proper awaiting of document.fonts.ready Promise
4. Preserved pyproject.toml, server.main(), and updated workflow
"""
from __future__ import annotations

import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import agentcut  # noqa: E402
from agentcut import browser_render, flat_reels, server  # noqa: E402


class TestV410PipeCleanupFonts(unittest.TestCase):
    def test_version_pyproject_and_server_main(self):
        self.assertTrue(agentcut.__version__.startswith(("4.", "5.")))
        self.assertTrue(callable(server.main))
        root = pathlib.Path(__file__).resolve().parent.parent
        pp = (root / "pyproject.toml").read_text(encoding="utf-8")
        self.assertGreater(len(pp), 100)
        self.assertTrue('version = "4.' in pp or 'version = "5.' in pp)
        self.assertIn("agentcut-mcp", pp)

    def test_document_fonts_ready_returns_promise_in_all_capture_paths(self):
        br_src = pathlib.Path(browser_render.__file__).read_text(encoding="utf-8")
        self.assertNotIn('document.fonts.ready.then(()=>{})', br_src)
        self.assertGreaterEqual(br_src.count('page.evaluate("() => document.fonts.ready")'), 3)

    def test_pipe_encode_kills_process_and_cleans_up_on_iterator_exception(self):
        killed = {"called": False}

        class _FakePipe:
            def __init__(self, data: bytes = b""):
                self._data = data
                self._read_done = False
                self.closed = False

            def write(self, _chunk: bytes) -> int:
                return len(_chunk)

            def read(self, _n: int = -1) -> bytes:
                if self._read_done:
                    return b""
                self._read_done = True
                return self._data

            def close(self) -> None:
                self.closed = True

        class _FakeProc:
            def __init__(self):
                self.stdin = _FakePipe()
                self.stderr = _FakePipe(b"x" * (128 * 1024))  # 128KB > 64KB OS pipe buffer
                self.returncode = None

            def poll(self):
                return self.returncode

            def kill(self):
                killed["called"] = True
                self.returncode = -9

            def wait(self, timeout=None):
                if self.returncode is None:
                    self.returncode = 0
                return self.returncode

        def _failing_gen():
            yield b"\x89PNG\r\n\x1a\nfakeframe"
            raise RuntimeError("simulated browser crash mid-stream")

        with tempfile.TemporaryDirectory() as td:
            out_mp4 = os.path.join(td, "out.mp4")
            with mock.patch.object(subprocess, "Popen", return_value=_FakeProc()):
                ok, info = browser_render.encode_png_stream_pipe(_failing_gen(), None, out_mp4)
            self.assertFalse(ok)
            self.assertEqual(info["code"], "PIPE_ENCODE_FAILED")
            self.assertTrue(killed["called"], "FFmpeg process must be killed when frame iterator fails")

    def test_pipe_encode_reads_large_stderr_concurrently_without_deadlock(self):
        # Real subprocess test: Python child writes >128KB to stderr while consuming stdin
        child_code = (
            "import sys; "
            "sys.stderr.write('E' * 150000); sys.stderr.flush(); "
            "data = sys.stdin.read(); "
            "open(sys.argv[1], 'wb').write(b'MP4OK' if data else b'')"
        )
        with tempfile.TemporaryDirectory() as td:
            out_mp4 = os.path.join(td, "out.mp4")
            real_popen = subprocess.Popen

            def _fake_ffmpeg_popen(_cmd, **kwargs):
                return real_popen([sys.executable, "-c", child_code, out_mp4], **kwargs)

            with mock.patch.object(subprocess, "Popen", side_effect=_fake_ffmpeg_popen):
                ok, info = browser_render.encode_png_stream_pipe([b"frame1", b"frame2"], None, out_mp4)
            self.assertTrue(ok, f"Expected concurrent stderr read to succeed, got {info}")
            self.assertEqual(info["frames"], 2)

    def test_render_browser_page_cleans_up_temp_dir_on_pipe_error(self):
        created_dirs: list[str] = []
        orig_get_fast = browser_render.get_fast_scratch_dir

        def _track_tmp(prefix: str = "agentcut-fast-") -> str:
            d = orig_get_fast(prefix=prefix)
            created_dirs.append(d)
            return d

        with tempfile.TemporaryDirectory() as td:
            out_mp4 = os.path.join(td, "out.mp4")
            with mock.patch.object(browser_render, "get_fast_scratch_dir", side_effect=_track_tmp):
                with mock.patch.object(browser_render, "PLAYWRIGHT_AVAILABLE", False):
                    ok, info = browser_render.render_browser_page(
                        "<html></html>", 2.0, None, out_mp4, pipe_mode=True
                    )
            self.assertFalse(ok)
            self.assertEqual(info["code"], "PLAYWRIGHT_MISSING")
            self.assertEqual(len(created_dirs), 1)
            self.assertFalse(
                os.path.exists(created_dirs[0]),
                f"Temp dir leaked on pipe_mode error: {created_dirs[0]}",
            )

    def test_render_flat_reels_frame_cleans_up_mkdtemp_even_on_error(self):
        created_dirs: list[str] = []
        orig_mkdtemp = tempfile.mkdtemp

        def _track_mkdtemp(*args, **kwargs):
            d = orig_mkdtemp(*args, **kwargs)
            if "agentcut-flat-frame-" in d:
                created_dirs.append(d)
            return d

        with tempfile.TemporaryDirectory() as td:
            wav = os.path.join(td, "s1.wav")
            # Minimal silent 0.5s wav
            import wave
            with wave.open(wav, "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(16000)
                wf.writeframes(b"\x00\x00" * 8000)
            spec = {
                "id": "cleanup_test",
                "palette": "cream",
                "scenes": [{"id": "s1", "type": "intro", "title": "اختبار", "narration": "s1.wav", "text": "اختبار تنظيف المجلد المؤقت."}],
            }
            out_png = os.path.join(td, "frame.png")
            with mock.patch.object(tempfile, "mkdtemp", side_effect=_track_mkdtemp):
                with mock.patch.object(browser_render, "capture_single_frame", return_value=(False, {"code": "FAIL"})):
                    ok, _ = flat_reels.render_flat_reels_frame(spec, 0.5, out_png, base_dir=td)
            self.assertFalse(ok)
            self.assertEqual(len(created_dirs), 1)
            self.assertFalse(
                os.path.exists(created_dirs[0]),
                f"Temp dir leaked in render_flat_reels_frame: {created_dirs[0]}",
            )


if __name__ == "__main__":
    unittest.main()
