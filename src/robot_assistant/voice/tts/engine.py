"""
Text-to-Speech engine using edge-tts CLI subprocess.

Why subprocess instead of async API?
  edge_tts internally uses aiohttp which creates a ThreadPoolExecutor.
  When the asyncio event loop is closed after each utterance, the executor
  enters "shutdown" state. On the NEXT call, edge_tts tries to reuse
  the dead executor and raises:
      RuntimeError: cannot schedule new futures after shutdown

  Running edge-tts as a separate process completely avoids this because
  each invocation gets its own fresh process, event loop, and executor.
"""

import subprocess
import tempfile
import os
import pygame


class TextToSpeech:
    def __init__(self):
        self.voice = "en-US-GuyNeural"
        pygame.mixer.init()

    def speak_sync(self, text: str):
        """Generate and play speech. Fully synchronous, no async."""
        if not text or not text.strip():
            return

        tmp = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
        tmp_path = tmp.name
        tmp.close()

        try:
            # Run edge-tts as a subprocess — isolated process, no shared state
            result = subprocess.run(
                [
                    "edge-tts",
                    "--voice", self.voice,
                    "--text", text,
                    "--write-media", tmp_path,
                ],
                capture_output=True,
                timeout=30,
            )

            if result.returncode != 0:
                print(f"[TTS] edge-tts failed: {result.stderr.decode()[:200]}")
                return

            if not os.path.exists(tmp_path) or os.path.getsize(tmp_path) == 0:
                print("[TTS] No audio generated")
                return

            pygame.mixer.music.load(tmp_path)
            pygame.mixer.music.play()

            while pygame.mixer.music.get_busy():
                pygame.time.Clock().tick(10)

            pygame.mixer.music.unload()

        except subprocess.TimeoutExpired:
            print("[TTS] Timeout generating speech")
        except Exception as e:
            print(f"[TTS] Error: {e}")
        finally:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass

def speak(text: str):
    tts = TextToSpeech()
    tts.speak_sync(text)
